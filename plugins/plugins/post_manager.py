"""
═══════════════════════════════════════════════════════════
✅ AUTO POST SYSTEM — post_manager.py
═══════════════════════════════════════════════════════════
Flow:
  DB Channel me file/batch aaye
        ↓
  Bot detect kare (debounce se media-group ikatha kare)
        ↓
  Admin ko DM kare preview + buttons ke saath
        ↓
  Admin: Category select → Channels select → SEND
        ↓
  Bot automatically: banner + caption + link laga ke
  selected channels pe post kare

NOTE: Ye PART 1 hai — sirf detection + notification.
Category/Channel select aur SEND logic PART 2 me aayega.
"""

import asyncio
import uuid
from pyrogram import Client, filters
from pyrogram.types import Message, InlineKeyboardMarkup, InlineKeyboardButton
from helper.helper_func import encode

# ════════════════════════════════════════════════
# 🗂️ CATEGORIES — yahan se naye add/remove kar sakte ho
# ════════════════════════════════════════════════
CATEGORIES = {
    "ANIME": "🎌 Anime",
    "MANHWA": "📖 Manhwa",
    "H_MANHWA": "🔞 H-Manhwa",
    "MOVIES": "🎬 Movies",
    "TVSHOWS": "📺 TV Shows",
    "TECH": "💻 Tech",
    "EDITING": "✂️ Editing",
    "CUSTOM": "📝 Custom",
}

# ════════════════════════════════════════════════
# ⏳ DEBOUNCE STATE (in-memory, per media_group_id)
# ════════════════════════════════════════════════
# Structure: { media_group_id: { "messages": [...], "task": asyncio.Task } }
_pending_groups = {}
DEBOUNCE_SECONDS = 3


def _get_monitored_channels(client: Client) -> set:
    """
    Saare monitored DB channels ka set banata hai:
    - client.db (primary)
    - client.db_channels me se jo 'is_active' True hain
    """
    monitored = set()

    primary = getattr(client, "db", None)
    if primary:
        monitored.add(primary)

    db_channels = getattr(client, "db_channels", {}) or {}
    for channel_id_str, channel_data in db_channels.items():
        if channel_data.get("is_active", True):
            try:
                monitored.add(int(channel_id_str))
            except (TypeError, ValueError):
                continue

    return monitored


async def _generate_batch_link(client: Client, channel_id: int, first_msg_id: int, last_msg_id: int) -> str:
    """
    Existing link_generator.py ke EXACT same pattern follow karta hai:
    get-{msg_id * abs(channel_id)}  (single)
    get-{first*abs(ch)}-{last*abs(ch)}  (range/batch)
    """
    converted_first = first_msg_id * abs(channel_id)
    if first_msg_id == last_msg_id:
        string = f"get-{converted_first}"
    else:
        converted_last = last_msg_id * abs(channel_id)
        string = f"get-{converted_first}-{converted_last}"

    base64_string = await encode(string)
    return f"https://t.me/{client.username}?start={base64_string}"


def _build_preview_text(batch_id: str, file_count: int, first_message: Message) -> str:
    """Admin DM me dikhne wala preview text banata hai."""
    caption_preview = ""
    if first_message.caption:
        text = first_message.caption
        caption_preview = text[:150] + ("…" if len(text) > 150 else "")
    elif first_message.text:
        text = first_message.text
        caption_preview = text[:150] + ("…" if len(text) > 150 else "")

    lines = [
        "<blockquote>🆕 ɴᴀʏᴀ ʙᴀᴛᴄʜ ᴅᴇᴛᴇᴄᴛ ʜᴜᴀ!</blockquote>",
        "",
        f"📦 ꜰɪʟᴇs: <code>{file_count}</code>",
    ]
    if caption_preview:
        lines.append(f"📝 ᴘʀᴇᴠɪᴇᴡ: {caption_preview}")
    lines.append("")
    lines.append("⬇️ ᴀᴀɢᴇ ʙᴀᴅʜɴᴇ ᴋᴇ ʟɪʏᴇ ᴄᴀᴛᴇɢᴏʀʏ ᴄʜᴜɴᴏ:")

    return "\n".join(lines)


def _build_category_buttons(batch_id: str) -> InlineKeyboardMarkup:
    """Step 1: Category selection buttons."""
    buttons = []
    row = []
    for key, label in CATEGORIES.items():
        row.append(InlineKeyboardButton(label, callback_data=f"pm_cat#{batch_id}#{key}"))
        if len(row) == 2:
            buttons.append(row)
            row = []
    if row:
        buttons.append(row)

    buttons.append([InlineKeyboardButton("❌ ᴄᴀɴᴄᴇʟ", callback_data=f"pm_cancel#{batch_id}")])
    return InlineKeyboardMarkup(buttons)


async def _notify_admins(client: Client, batch_id: str, first_message: Message, file_count: int):
    """
    Saare admins (client.admins list — owner included) ko DM bhejta hai
    preview + category-select buttons ke saath.
    """
    admins = getattr(client, "admins", [])
    if not admins:
        client.LOGGER(__name__, client.name).warning(
            f"[post_manager] Naya batch {batch_id} detect hua but client.admins list khaali hai!"
        )
        return

    text = _build_preview_text(batch_id, file_count, first_message)
    markup = _build_category_buttons(batch_id)

    for admin_id in admins:
        try:
            if first_message.photo or first_message.video or first_message.document:
                await first_message.copy(chat_id=admin_id, caption=text, reply_markup=markup)
            else:
                await client.send_message(chat_id=admin_id, text=text, reply_markup=markup)
        except Exception as e:
            client.LOGGER(__name__, client.name).warning(
                f"[post_manager] Admin {admin_id} ko batch notify karne me error: {e}"
            )
            continue


async def _finalize_batch(client: Client, media_group_id):
    """
    Debounce timeout ke baad call hota hai — saare collected messages ko
    ek batch me finalize karke DB me save karta hai aur admin ko notify karta hai.
    """
    await asyncio.sleep(DEBOUNCE_SECONDS)

    group = _pending_groups.pop(media_group_id, None)
    if not group:
        return

    messages: list[Message] = group["messages"]
    if not messages:
        return

    messages.sort(key=lambda m: m.id)
    first_message = messages[0]
    last_message = messages[-1]
    channel_id = first_message.chat.id

    batch_id = str(uuid.uuid4())[:8]
    file_ids = [m.id for m in messages]

    link = await _generate_batch_link(client, channel_id, first_message.id, last_message.id)

    db = getattr(client, "mongodb", None)  # ✅ Confirmed: self.mongodb = MongoDB(db_uri, db_name) in bot.py
    if db:
        await db.save_recent_batch(batch_id, {
            "channel_id": channel_id,
            "message_ids": file_ids,
            "first_msg_id": first_message.id,
            "last_msg_id": last_message.id,
            "file_count": len(messages),
            "link": link,
            "status": "pending",
            "category": None,
            "selected_channels": [],
        })

    await _notify_admins(client, batch_id, first_message, len(messages))


@Client.on_message(filters.channel & filters.incoming)
async def detect_new_batch(client: Client, message: Message):
    """
    Naya post DB channel(s) me detect karta hai.
    Agar media_group hai to debounce karke group banata hai,
    warna single-file batch turant process karta hai.
    """
    monitored_channels = _get_monitored_channels(client)
    if message.chat.id not in monitored_channels:
        return

    media_group_id = message.media_group_id

    if media_group_id:
        if media_group_id not in _pending_groups:
            _pending_groups[media_group_id] = {"messages": [], "task": None}
            task = asyncio.create_task(_finalize_batch(client, media_group_id))
            _pending_groups[media_group_id]["task"] = task

        _pending_groups[media_group_id]["messages"].append(message)
    else:
        # Single file — fake ek single-item group id se seedha process karo
        fake_group_id = f"single_{message.chat.id}_{message.id}"
        _pending_groups[fake_group_id] = {"messages": [message], "task": None}
        asyncio.create_task(_finalize_batch(client, fake_group_id))