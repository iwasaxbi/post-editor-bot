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
from pyrogram.types import Message, InlineKeyboardMarkup, InlineKeyboardButton, CallbackQuery
from pyrogram.errors import FloodWait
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
   def _get_monitored_channels(client: Client) -> set:
    monitored = set()

    # Primary DB channel
    primary = getattr(client, "db", None)
    if primary:
        try:
            monitored.add(int(primary))
        except (TypeError, ValueError):
            pass

    # primary_db_channel bhi check karo
    primary2 = getattr(client, "primary_db_channel", None)
    if primary2:
        try:
            monitored.add(int(primary2))
        except (TypeError, ValueError):
            pass

    # Extra DB channels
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
    client.LOGGER(__name__, client.name).info(
        f"[post_manager] Message from {message.chat.id} | Monitored: {monitored_channels}"
    )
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

# ═══════════════════════════════════════════════════════════
# ✅ PART 2 — CATEGORY SELECT → CHANNEL SELECT → SEND → POST
# ═══════════════════════════════════════════════════════════
PLACEHOLDERS = ["title", "status", "episodes", "quality", "audio", "genres", "synopsis"]


def _build_channel_buttons(batch_id: str, category: str, channels: list, selected: list) -> InlineKeyboardMarkup:
    """Step 2: Channel multi-select buttons (toggle on/off)."""
    buttons = []
    for ch in channels:
        ch_id = ch["channel_id"]
        title = ch.get("title") or str(ch_id)
        mark = "✅" if ch_id in selected else "⬜"
        buttons.append([InlineKeyboardButton(
            f"{mark} {title}",
            callback_data=f"pm_ch#{batch_id}#{ch_id}"
        )])

    if not channels:
        buttons.append([InlineKeyboardButton("⚠️ ɪs ᴄᴀᴛᴇɢᴏʀʏ ᴍᴇ ᴋᴏɪ ᴄʜᴀɴɴᴇʟ ɴᴀʜɪ ʜᴀɪ", callback_data="pm_noop")])

    footer = []
    if selected:
        footer.append(InlineKeyboardButton("✅ SEND", callback_data=f"pm_send#{batch_id}"))
    footer.append(InlineKeyboardButton("⬅️ ʙᴀᴄᴋ", callback_data=f"pm_back_cat#{batch_id}"))
    footer.append(InlineKeyboardButton("❌ ᴄᴀɴᴄᴇʟ", callback_data=f"pm_cancel#{batch_id}"))
    buttons.append(footer)

    return InlineKeyboardMarkup(buttons)


def _format_caption(template: str, batch_data: dict, link: str) -> str:
    """
    {title}, {status}, {episodes}, {quality}, {audio}, {genres}, {synopsis}
    placeholders ko batch_data se fill karta hai. Missing placeholder = empty string.
    Link ke liye {download_link} bhi support karta hai.
    """
    if not template:
        template = "{title}"

    values = {key: batch_data.get(key, "") for key in PLACEHOLDERS}
    values["download_link"] = link

    try:
        return template.format(**values)
    except (KeyError, IndexError):
        # Agar template me koi unknown placeholder hai to crash mat karo
        result = template
        for key, val in values.items():
            result = result.replace("{" + key + "}", str(val))
        return result


@Client.on_callback_query(filters.regex(r"^pm_cat#"))
async def on_category_select(client: Client, cq: CallbackQuery):
    """Step 1 → Step 2: Category select hone par channels list dikhao."""
    _, batch_id, category = cq.data.split("#")

    db = client.mongodb
    await db.update_recent_batch(batch_id, {"category": category})

    channels = await db.get_category_channels(category)
    label = CATEGORIES.get(category, category)

    text = (
        f"{cq.message.text or cq.message.caption}\n\n"
        f"<blockquote>✓ ᴄᴀᴛᴇɢᴏʀʏ: {label}</blockquote>\n"
        f"⬇️ ᴀᴀɢᴇ ʙᴀᴅʜɴᴇ ᴋᴇ ʟɪʏᴇ ᴄʜᴀɴɴᴇʟ(s) ᴄʜᴜɴᴏ:"
    ) if cq.message.text else f"<blockquote>✓ ᴄᴀᴛᴇɢᴏʀʏ: {label}</blockquote>\n⬇️ ᴄʜᴀɴɴᴇʟ(s) ᴄʜᴜɴᴏ:"

    markup = _build_channel_buttons(batch_id, category, channels, [])

    try:
        if cq.message.caption is not None:
            await cq.message.edit_caption(text, reply_markup=markup)
        else:
            await cq.message.edit_text(text, reply_markup=markup)
    except Exception:
        pass
    await cq.answer()


@Client.on_callback_query(filters.regex(r"^pm_ch#"))
async def on_channel_toggle(client: Client, cq: CallbackQuery):
    """Step 2: Channel select/deselect toggle karo."""
    _, batch_id, ch_id = cq.data.split("#")
    ch_id = int(ch_id)

    db = client.mongodb
    batch = await db.get_recent_batch(batch_id)
    category = batch.get("category")
    if not category:
        return await cq.answer("✗ Pehle category select karo!", show_alert=True)

    selected = batch.get("selected_channels", [])
    if ch_id in selected:
        selected.remove(ch_id)
    else:
        selected.append(ch_id)

    await db.update_recent_batch(batch_id, {"selected_channels": selected})

    channels = await db.get_category_channels(category)
    markup = _build_channel_buttons(batch_id, category, channels, selected)

    try:
        await cq.edit_message_reply_markup(markup)
    except Exception:
        pass
    await cq.answer()


@Client.on_callback_query(filters.regex(r"^pm_back_cat#"))
async def on_back_to_category(client: Client, cq: CallbackQuery):
    """Step 2 → Step 1: Wapas category list pe."""
    _, batch_id = cq.data.split("#")
    markup = _build_category_buttons(batch_id)
    try:
        if cq.message.caption is not None:
            await cq.message.edit_caption(cq.message.caption.split("\n\n<blockquote>✓")[0], reply_markup=markup)
        else:
            await cq.message.edit_text(cq.message.text.split("\n\n<blockquote>✓")[0], reply_markup=markup)
    except Exception:
        pass
    await cq.answer()


@Client.on_callback_query(filters.regex(r"^pm_cancel#"))
async def on_cancel_batch(client: Client, cq: CallbackQuery):
    """Batch cancel karo aur DB se clean karo."""
    _, batch_id = cq.data.split("#")
    db = client.mongodb
    await db.delete_recent_batch(batch_id)
    try:
        if cq.message.caption is not None:
            await cq.message.edit_caption("<blockquote>❌ ᴄᴀɴᴄᴇʟʟᴇᴅ</blockquote>")
        else:
            await cq.message.edit_text("<blockquote>❌ ᴄᴀɴᴄᴇʟʟᴇᴅ</blockquote>")
    except Exception:
        pass
    await cq.answer("Cancelled")


@Client.on_callback_query(filters.regex(r"^pm_noop$"))
async def on_noop(client: Client, cq: CallbackQuery):
    await cq.answer("Settings me jaa kar pehle is category me channel add karo!", show_alert=True)


@Client.on_callback_query(filters.regex(r"^pm_send#"))
async def on_send_post(client: Client, cq: CallbackQuery):
    """
    FINAL STEP: Banner + caption format + download button laga ke
    saare selected channels pe post karo.
    """
    _, batch_id = cq.data.split("#")
    db = client.mongodb

    batch = await db.get_recent_batch(batch_id)
    if not batch:
        return await cq.answer("✗ Batch expire ho gaya ya already posted!", show_alert=True)

    category = batch.get("category")
    selected_channels = batch.get("selected_channels", [])
    link = batch.get("link")

    if not category or not selected_channels:
        return await cq.answer("✗ Category ya Channel select nahi hua!", show_alert=True)

    await cq.answer("⏳ Posting...")
    try:
        if cq.message.caption is not None:
            await cq.message.edit_caption("<blockquote>⏳ ᴘᴏsᴛɪɴɢ... ᴘʟᴇᴀsᴇ ᴡᴀɪᴛ</blockquote>")
        else:
            await cq.message.edit_text("<blockquote>⏳ ᴘᴏsᴛɪɴɢ... ᴘʟᴇᴀsᴇ ᴡᴀɪᴛ</blockquote>")
    except Exception:
        pass

    template = await db.get_post_template(category)
    banner_file_id = template.get("banner_file_id")
    caption_format = template.get("caption_format") or "{title}\n\n{synopsis}"

    caption = _format_caption(caption_format, batch, link)
    post_settings = await db.get_post_settings(category)

    download_markup = InlineKeyboardMarkup([
        [InlineKeyboardButton("📥 ᴅᴏᴡɴʟᴏᴀᴅ", url=link)]
    ])

    posted_count = 0
    failed_channels = []

    for ch_id in selected_channels:
        try:
            if banner_file_id:
                await client.send_photo(
                    chat_id=ch_id,
                    photo=banner_file_id,
                    caption=caption,
                    reply_markup=download_markup,
                    disable_notification=not post_settings.get("notify", True),
                    has_spoiler=False,
                    protect_content=post_settings.get("protected", False),
                )
            else:
                await client.send_message(
                    chat_id=ch_id,
                    text=caption,
                    reply_markup=download_markup,
                    disable_notification=not post_settings.get("notify", True),
                    protect_content=post_settings.get("protected", False),
                )
            posted_count += 1
        except FloodWait as e:
            await asyncio.sleep(e.value if hasattr(e, "value") else e.x)
            try:
                if banner_file_id:
                    await client.send_photo(
                        chat_id=ch_id, photo=banner_file_id, caption=caption,
                        reply_markup=download_markup, protect_content=post_settings.get("protected", False),
                    )
                else:
                    await client.send_message(
                        chat_id=ch_id, text=caption, reply_markup=download_markup,
                        protect_content=post_settings.get("protected", False),
                    )
                posted_count += 1
            except Exception as e2:
                failed_channels.append(str(ch_id))
                client.LOGGER(__name__, client.name).warning(f"[post_manager] Post failed to {ch_id}: {e2}")
        except Exception as e:
            failed_channels.append(str(ch_id))
            client.LOGGER(__name__, client.name).warning(f"[post_manager] Post failed to {ch_id}: {e}")

    await db.update_recent_batch(batch_id, {"status": "posted"})

    result_text = f"<blockquote>✓ ᴘᴏsᴛᴇᴅ ᴛᴏ {posted_count}/{len(selected_channels)} ᴄʜᴀɴɴᴇʟs!</blockquote>"
    if failed_channels:
        result_text += f"\n\n⚠️ ꜰᴀɪʟᴇᴅ: {', '.join(failed_channels)}"

    try:
        if cq.message.caption is not None:
            await cq.message.edit_caption(result_text)
        else:
            await cq.message.edit_text(result_text)
    except Exception:
        pass