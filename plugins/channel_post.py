import asyncio
import uuid
from pyrogram import filters, Client
from plugins.post_manager import _edit_states
from pyrogram.types import Message, InlineKeyboardMarkup, InlineKeyboardButton
from pyrogram.errors import FloodWait
from helper.helper_func import encode

#===============================================================#

@Client.on_message(filters.private & filters.incoming & ~filters.command(['start', 'shortner','users','broadcast','batch','genlink','stats', 'pbroadcast', 'db', 'adddb', 'add_db', 'removedb', 'rm_db', 'ban', 'unban', 'addpremium', 'delpremium', 'premiumusers', 'request', 'profile', 'plans', 'setqr', 'cleanupusers', 'custom_batch', 'done', 'retrybroadcast', 'resetstate', 'nbatch']))
async def channel_post(client: Client, message: Message):
    # ✅ FIX: Agar admin edit mode mein hai, toh ye handler text ko link-generator mein nahi fasaega
    if message.from_user and message.from_user.id in _edit_states:
        return

    if not message.from_user or message.from_user.id not in client.admins:
        return await message.reply(client.reply_text or "ɪ ᴅᴏɴ'ᴛ ᴜɴᴅᴇʀsᴛᴀɴᴅ ᴛʜɪs. ᴜsᴇ /start ᴛᴏ ʙᴇɢɪɴ.")
        
    reply_text = await message.reply_text("Please Wait...!", quote = True)
    try:
        post_message = await message.copy(chat_id = client.db, disable_notification=True)
    except FloodWait as e:
        await asyncio.sleep(e.value)
        post_message = await message.copy(chat_id = client.db, disable_notification=True)
    except Exception as e:
        print(e)
        await reply_text.edit_text("Something went Wrong..!")
        return
        
    converted_id = post_message.id * abs(client.db)
    string = f"get-{converted_id}"
    base64_string = await encode(string)
    link = f"https://t.me/{client.username}?start={base64_string}"

    # ✅ FIXED: Dynamic checking from Database
    buttons = [[InlineKeyboardButton("🔁 Share URL", url=f'https://telegram.me/share/url?url={link}')]]
    
    db = getattr(client, "mongodb", None)
    if db:
        try:
            # Check custom collection first
            db_coll = db.db["post_templates"]
            tmpl = await db_coll.find_one({"custom_button_text": {"$exists": True, "$ne": ""}})
            if tmpl:
                btn_text = tmpl.get("custom_button_text")
                btn_url = tmpl.get("custom_button_url")
                if btn_text and btn_url:
                    buttons.append([InlineKeyboardButton(btn_text, url=btn_url)])
        except Exception:
            pass

    reply_markup = InlineKeyboardMarkup(buttons)

    await reply_text.edit(f"<b>Here is your link</b>\n\n{link}", reply_markup=reply_markup, disable_web_page_preview = True)

    if not client.disable_btn:
        await post_message.edit_reply_markup(reply_markup)

#===============================================================#

_pm_pending = {}
DEBOUNCE_SECONDS = 3

def _get_monitored_channels(client: Client) -> set:
    monitored = set()
    primary = getattr(client, "db", None)
    if primary:
        try:
            monitored.add(int(primary))
        except (TypeError, ValueError):
            pass
    primary2 = getattr(client, "primary_db_channel", None)
    if primary2:
        try:
            monitored.add(int(primary2))
        except (TypeError, ValueError):
            pass
    db_channels = getattr(client, "db_channels", {}) or {}
    for channel_id_str, channel_data in db_channels.items():
        if channel_data.get("is_active", True):
            try:
                monitored.add(int(channel_id_str))
            except (TypeError, ValueError):
                continue
    return monitored

async def _generate_batch_link(client: Client, channel_id: int, first_msg_id: int, last_msg_id: int) -> str:
    converted_first = first_msg_id * abs(channel_id)
    if first_msg_id == last_msg_id:
        string = f"get-{converted_first}"
    else:
        converted_last = last_msg_id * abs(channel_id)
        string = f"get-{converted_first}-{converted_last}"
    base64_string = await encode(string)
    return f"https://t.me/{client.username}?start={base64_string}"

def _build_preview_text(batch_id: str, file_count: int, first_message: Message) -> str:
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
    lines.append("⬇️ ᴄᴀᴛᴇɢᴏʀʏ ᴄʜᴜɴᴏ:")
    return "\n".join(lines)

CATEGORIES = {
    "ANIME": "ᴀɴɪᴍᴇ",
    "MANHWA": "ᴍᴀɴʜᴡᴀ",
    "H_MANHWA": "ʜ-ᴍᴀɴʜᴡᴀ",
    "MOVIES": "ᴍᴏᴠɪᴇs",
    "TVSHOWS": "ᴛᴠ sʜᴏᴡs",
    "TECH": "ᴛᴇᴄʜ",
    "EDITING": "ᴇᴅɪᴛɪɴɢ",
    "CUSTOM": "ᴄᴜsᴛᴏᴍ",
}

def _build_category_buttons(batch_id: str) -> InlineKeyboardMarkup:
    buttons = []
    row = []
    for key, label in CATEGORIES.items():
        row.append(InlineKeyboardButton(label, callback_data=f"pm_cat#{batch_id}#{key}"))
        if len(row) == 2:
            buttons.append(row)
            row = []
    if row:
        buttons.append(row)
    buttons.append([InlineKeyboardButton("ᴄᴀɴᴄᴇʟ", callback_data=f"pm_cancel#{batch_id}")])
    return InlineKeyboardMarkup(buttons)

async def _notify_admins(client: Client, batch_id: str, first_message: Message, file_count: int):
    admins = getattr(client, "admins", [])
    if not admins:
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
            client.LOGGER(__name__, client.name).warning(f"[post_manager] Admin {admin_id} notify error: {e}")

async def _finalize_batch(client: Client, group_key: str):
    await asyncio.sleep(DEBOUNCE_SECONDS)
    group = _pm_pending.pop(group_key, None)
    if not group:
        return
    messages = group["messages"]
    if not messages:
        return
    messages.sort(key=lambda m: m.id)
    first_message = messages[0]
    last_message = messages[-1]
    channel_id = first_message.chat.id

    batch_id = str(uuid.uuid4())[:8]
    link = await _generate_batch_link(client, channel_id, first_message.id, last_message.id)

    # ✅ FIX: Original text/caption + banner (agar photo hai) save karo
    is_text_only = not (first_message.photo or first_message.video or first_message.document)
    original_text = first_message.text or first_message.caption or ""
    original_banner = first_message.photo.file_id if first_message.photo else ""

    db = getattr(client, "mongodb", None)
    if db:
        await db.save_recent_batch(batch_id, {
            "channel_id": channel_id,
            "message_ids": [m.id for m in messages],
            "first_msg_id": first_message.id,
            "last_msg_id": last_message.id,
            "file_count": len(messages),
            "link": link,
            "status": "pending",
            "category": None,
            "selected_channels": [],
            "is_text_only": is_text_only,
            "message_text": original_text,
            "original_banner": original_banner,
        })
    await _notify_admins(client, batch_id, first_message, len(messages))
    
#===============================================================#

@Client.on_message(filters.channel & filters.incoming)
async def new_post(client: Client, message: Message):
    monitored = _get_monitored_channels(client)
    client.LOGGER(__name__, client.name).info(
        f"[post_manager] MSG from {message.chat.id} | Monitored: {monitored}"
    )
    if message.chat.id in monitored:
        media_group_id = message.media_group_id
        if media_group_id:
            if media_group_id not in _pm_pending:
                _pm_pending[media_group_id] = {"messages": []}
                asyncio.create_task(_finalize_batch(client, media_group_id))
            _pm_pending[media_group_id]["messages"].append(message)
        else:
            fake_key = f"single_{message.chat.id}_{message.id}"
            _pm_pending[fake_key] = {"messages": [message]}
            asyncio.create_task(_finalize_batch(client, fake_key))

    if message.chat.id != client.db:
        return
    if client.disable_btn:
        return

    converted_id = message.id * abs(client.db)
    string = f"get-{converted_id}"
    base64_string = await encode(string)
    link = f"https://t.me/{client.username}?start={base64_string}"
    
    # ✅ OVERRIDE CHECK: Agar DB me custom URL button set hai toh default INLINE ko replace karega
    buttons = []
    custom_btn_added = False
    
    db = getattr(client, "mongodb", None)
    if db:
        try:
            db_coll = db.db["post_templates"]
            tmpl = await db_coll.find_one({"custom_button_text": {"$exists": True, "$ne": ""}})
            if tmpl:
                btn_text = tmpl.get("custom_button_text")
                btn_url = tmpl.get("custom_button_url")
                if btn_text and btn_url:
                    buttons.append([InlineKeyboardButton(btn_text, url=btn_url)])
                    custom_btn_added = True
        except Exception:
            pass

    # Agar koi custom button nahi mila tabhi default share url button banega
    if not custom_btn_added:
        buttons.append([InlineKeyboardButton("Share URL", url=f'https://telegram.me/share/url?url={link}')])
            
    reply_markup = InlineKeyboardMarkup(buttons)
    try:
        await message.edit_reply_markup(reply_markup)
    except Exception as e:
        print(e)
        pass

_custom_batch_state = {}

@Client.on_message(filters.private & filters.command(["custom_batch"]))
async def custom_batch_start(client: Client, message: Message):
    if message.from_user.id not in client.admins:
        return
    _custom_batch_state[message.from_user.id] = []
    await message.reply_text(
        "🟢 Custom batch mode ON.\nAb messages bhejo (forward ya normal, kisi bhi source se).\nKhatam hone par /done bhejo."
    )

@Client.on_message(filters.private & filters.command(["done"]))
async def custom_batch_done(client: Client, message: Message):
    if message.from_user.id not in client.admins:
        return
    pairs = _custom_batch_state.pop(message.from_user.id, None)
    if pairs is None:
        return await message.reply_text("❌ Koi custom_batch active nahi hai.")
    if not pairs:
        return await message.reply_text("❌ Koi message add nahi kiya gaya.")

    # ✅ FIX: Poori ID list ko link mein encode karne se payload 64-char
    # Telegram limit se bahar chala jata tha (isliye link click karne par
    # kuch hota hi nahi tha — Telegram silently drop kar deta tha).
    # Ab sirf ek chhota batch_id link mein jaata hai, poori list (order
    # exactly waisa hi jaisa collect hua) DB mein store hoti hai.
    # ✅ FIX: pehle copied.id (client.db mein copy hone ka order) se sort
    # karte the, jo concurrent/async processing ki wajah se admin ke asli
    # bhejne ke order se match nahi karta tha. Ab original message.id
    # (jis order mein admin ne bheja) ke hisaab se sort karte hain, phir
    # sirf copied ids nikalte hain — is se serial order guaranteed rehta hai.
    ids = [copied_id for _, copied_id in sorted(pairs)]

    batch_id = str(uuid.uuid4())[:8]
    db = getattr(client, "mongodb", None)
    if db:
        await db.save_recent_batch(batch_id, {
            "channel_id": client.db,
            "message_ids": ids,
        })

    string = f"cbatch2-{batch_id}"
    base64_string = await encode(string)
    link = f"https://t.me/{client.username}?start={base64_string}"

    await message.reply_text(f"<b>Custom batch ready ✅</b>\n\n{link}", disable_web_page_preview=True)

# ✅ FIX 1: group=5 → group=-200 taaki post_manager.py ka group=-100 wala
#    forward/link-catch-all handler chalne se PEHLE hi ye collector chal
#    jaaye aur stop_propagation() kar de — isse dono handlers ek saath
#    trigger hoke "link + collector" dono chalne wala bug fix ho gaya.
# ✅ FIX 2: FloodWait.x → FloodWait.value (Pyrogram 2.x mein .x attribute
#    exist nahi karta, isse AttributeError crash ho raha tha).
@Client.on_message(filters.private & filters.incoming & ~filters.command(["custom_batch", "done", "start"]), group=-200)
async def custom_batch_collector(client: Client, message: Message):
    if message.from_user.id not in client.admins:
        return
    if message.from_user.id not in _custom_batch_state:
        return  # state active nahi hai, ignore — normal flow chalega

    # ✅ SAFETY: agar ye kisi bhi command jaisa text hai, collect mat karo
    # (isse purana bug fix hua jahan '/done' khud hi ek batch item ban jata tha)
    if message.text and message.text.strip().startswith("/"):
        return

    try:
        copied = await message.copy(chat_id=client.db, disable_notification=True)
    except FloodWait as e:
        await asyncio.sleep(e.value)
        copied = await message.copy(chat_id=client.db, disable_notification=True)
    except Exception as e:
        print(e)
        return await message.reply_text("❌ Message store karne mein error aaya.")

    _custom_batch_state[message.from_user.id].append((message.id, copied.id))
    await message.reply_text(f"✅ Added ({len(_custom_batch_state[message.from_user.id])} total). /done jab khatam ho.")
    message.stop_propagation()