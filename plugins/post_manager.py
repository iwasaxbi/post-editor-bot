import asyncio
import uuid
from datetime import datetime
from pyrogram import Client, filters
from pyrogram.types import Message, InlineKeyboardMarkup, InlineKeyboardButton, CallbackQuery, InputMediaPhoto
from pyrogram.errors import FloodWait, MessageNotModified
from helper.helper_func import encode

CATEGORIES = {
    "ANIME": "🎌 ᴀɴɪᴍᴇ",
    "MANHWA": "📖 ᴍᴀɴʜᴡᴀ",
    "H_MANHWA": "🔞 ʜ-ᴍᴀɴʜᴡᴀ",
    "MOVIES": "🎬 ᴍᴏᴠɪᴇs",
    "TVSHOWS": "📺 ᴛᴠ sʜᴏᴡs",
    "TECH": "💻 ᴛᴇᴄʜ",
    "EDITING": "✂️ ᴇᴅɪᴛɪɴɢ",
    "CUSTOM": "📝 ᴄᴜsᴛᴏᴍ",
}

_pending_groups = {}
DEBOUNCE_SECONDS = 3
_edit_states = {}

# ═══════════════════════════════════════════════════════════
# PART 1 — AUTOMATIC BATCH DETECTION & MONITORING
# ═══════════════════════════════════════════════════════════

def _get_monitored_channels(client: Client) -> set:
    monitored = set()
    primary = getattr(client, "db", None)
    if primary:
        try: monitored.add(int(primary))
        except: pass

    primary2 = getattr(client, "primary_db_channel", None)
    if primary2:
        try: monitored.add(int(primary2))
        except: pass

    db_channels = getattr(client, "db_channels", {}) or {}
    for channel_id_str, channel_data in db_channels.items():
        if channel_data.get("is_active", True):
            try: monitored.add(int(channel_id_str))
            except: continue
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

async def _finalize_batch(client: Client, media_group_id):
    await asyncio.sleep(DEBOUNCE_SECONDS)
    group = _pending_groups.pop(media_group_id, None)
    if not group: return

    messages: list = group["messages"]
    if not messages: return

    messages.sort(key=lambda m: m.id)
    first_message = messages[0]
    last_message = messages[-1]
    channel_id = first_message.chat.id

    batch_id = str(uuid.uuid4())[:8]
    file_ids = [m.id for m in messages]

    link = await _generate_batch_link(client, channel_id, first_message.id, last_message.id)
    title = first_message.caption[:40] if first_message.caption else (first_message.text[:40] if first_message.text else "ᴜɴᴛɪᴛʟᴇᴅ ʙᴀᴛᴄʜ")
    raw_caption = first_message.caption or first_message.text or "ɴᴏ ᴄᴀᴘᴛɪᴏɴ"
    post_time = datetime.now().strftime("%I:%M %p")

    db = getattr(client, "mongodb", None)
    if db:
        await db.db["recent_batches"].update_one(
            {"batch_id": batch_id},
            {"$set": {
                "batch_id": batch_id,
                "channel_id": channel_id,
                "message_ids": file_ids,
                "first_msg_id": first_message.id,
                "last_msg_id": last_message.id,
                "file_count": len(messages),
                "link": link,
                "status": "pending",
                "category": None,
                "selected_channels": [],
                "title": title,
                "custom_caption": raw_caption,
                "post_time": post_time,
                "custom_btn_text": "",
                "custom_btn_url": ""
            }},
            upsert=True
        )

# ═══════════════════════════════════════════════════════════
# PART 2 — DISPATCH LOGIC
# ═══════════════════════════════════════════════════════════

def _format_caption(template: str, batch_data: dict, link: str) -> str:
    if batch_data.get("custom_caption"):
        return batch_data["custom_caption"]
    return batch_data.get("title", "No Title")

# ═══════════════════════════════════════════════════════════
# PART 3 — FORWARD & INTERACTIVE LIVE EDIT PANEL
# ═══════════════════════════════════════════════════════════

@Client.on_message(filters.private & (filters.forwarded or filters.incoming))
async def handle_incoming_or_forward(client: Client, message: Message):
    admins = getattr(client, "admins", [])
    if message.from_user.id not in admins: return

    chat_id, msg_id = None, None
    if message.forward_from_chat and message.forward_from_chat.type == "channel":
        chat_id = message.forward_from_chat.id
        msg_id = message.forward_from_message_id
    elif message.text and ("t.me/" in message.text):
        parts = message.text.split("/")
        if len(parts) >= 5:
            try:
                chat_id = parts[-2]
                msg_id = int(parts[-1].split("?")[0])
                if chat_id.isdigit(): chat_id = int(f"-100{chat_id}")
            except: pass

    # If it's a normal reply text for editing a state
    if not chat_id or not msg_id:
        if not message.text or message.text.startswith("/"): return
        
        state = _edit_states.get(message.from_user.id)
        if state and state.get("action"):
            action = state["action"]
            batch_id = state["batch_id"]
            db = client.mongodb
            
            if action == "edit_title":
                await db.db["recent_batches"].update_one({"batch_id": batch_id}, {"$set": {"title": message.text}})
            elif action == "edit_caption":
                await db.db["recent_batches"].update_one({"batch_id": batch_id}, {"$set": {"custom_caption": message.text}})
            elif action == "edit_banner":
                banner_id = message.photo.file_id if message.photo else message.text
                await db.db["recent_batches"].update_one({"batch_id": batch_id}, {"$set": {"custom_banner": banner_id}})
            elif action == "edit_button":
                if "||" in message.text:
                    b_txt, b_url = message.text.split("||", 1)
                    await db.db["recent_batches"].update_one(
                        {"batch_id": batch_id}, 
                        {"$set": {"custom_btn_text": b_txt.strip(), "custom_btn_url": b_url.strip()}}
                    )
                else:
                    return await message.reply_text("<blockquote>❌ ɢᴀʟᴀᴛ ꜰᴏʀᴍᴀᴛ!\n\nᴛᴇxᴛ 'Button Text || Link' ꜰᴏʀᴍᴀᴛ ᴍᴇ ʙʜᴇᴊᴇɪɴ.</blockquote>")

            _edit_states[message.from_user.id] = {"batch_id": batch_id}
            
            # Deleting the input message to keep logs clean
            try: await message.delete()
            except: pass
            
            # Refresh control panel
            batch_data = await db.db["recent_batches"].find_one({"batch_id": batch_id})
            if state.get("msg_id"):
                try:
                    await client.edit_message_text(
                        chat_id=message.chat.id,
                        message_id=state["msg_id"],
                        text=_build_panel_text(batch_data),
                        reply_markup=_build_panel_markup(batch_id)
                    )
                    return
                except: pass
            await show_edit_panel(message, batch_id)
        return

    batch_id = f"fwd_{msg_id}"
    db = client.mongodb
    post_time = datetime.now().strftime("%I:%M %p")
    raw_caption = message.caption or message.text or "ɴᴏ ᴄᴀᴘᴛɪᴏɴ"
    title = raw_caption[:40].replace("\n", " ")

    await db.db["recent_batches"].update_one(
        {"batch_id": batch_id},
        {"$set": {
            "batch_id": batch_id,
            "channel_id": chat_id,
            "status": "posted",
            "title": title,
            "custom_caption": raw_caption,
            "post_time": post_time,
            "link": f"https://t.me/c/{str(chat_id)[4:]}/{msg_id}"
        }}, upsert=True
    )
    
    await db.db["posted_message_ids"].update_one(
        {"batch_id": batch_id},
        {"$set": {"channel_message_map": {str(chat_id): msg_id}}}, upsert=True
    )

    _edit_states[message.from_user.id] = {"batch_id": batch_id}
    await show_edit_panel(message, batch_id)

def _build_panel_text(b: dict) -> str:
    return (
        "<blockquote>⚙️ ᴍᴀɴᴀɢᴇ ᴘᴏsᴛᴇᴅ ʙᴀᴛᴄʜ</blockquote>\n\n"
        f"📝 **ᴛɪᴛʟᴇ:** `{b.get('title')}`\n"
        f"🕒 **ᴘᴏsᴛ ᴛɪᴍɪɴɢ:** `{b.get('post_time', 'Unknown')}`\n"
        f"🆔 **ʙᴀᴛᴄʜ ɪᴅ:** `{b.get('batch_id')}`\n\n"
        f"💬 **ᴄᴀᴘᴛɪᴏɴ ᴘʀᴇᴠɪᴇᴡ:**\n`{b.get('custom_caption', 'No Caption')[:300]}`\n\n"
        "__⚙️ ɴɪᴄʜᴇ ᴅɪʏᴇ ɢᴀʏᴇ ᴘᴀʀᴀᴍᴇᴛᴇʀs ᴋᴏ ᴇᴅɪᴛ ᴋᴀʀᴋᴇ ʟɪᴠᴇ ᴄʜᴀɴɴᴇʟ ᴘᴏsᴛs ᴜᴘᴅᴀᴛᴇ ᴋᴀʀᴇɪɴ!__"
    )

def _build_panel_markup(batch_id: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("📝 ᴇᴅɪᴛ ᴛɪᴛʟᴇ", callback_data=f"pme_title_{batch_id}"),
         InlineKeyboardButton("🖼️ ᴇᴅɪᴛ ʙᴀɴɴᴇʀ", callback_data=f"pme_banner_{batch_id}")],
        [InlineKeyboardButton("✍️ ᴇᴅɪᴛ ᴄᴀᴘᴛɪᴏɴ", callback_data=f"pme_caption_{batch_id}"),
         InlineKeyboardButton("🔗 ᴇᴅɪᴛ ᴜʀʟ ʙᴛɴs", callback_data=f"pme_button_{batch_id}")],
        [InlineKeyboardButton("🔄 ᴀᴘᴘʟʏ sᴀꜰᴇ sʏɴᴄ ɴᴏᴡ", callback_data=f"pm_full_sync_#{batch_id}")],
        [InlineKeyboardButton("❌ ʙᴀᴄᴋ / ᴄʟᴏsᴇ", callback_data="pm_fwdcancel")]
    ])

async def show_edit_panel(message: Message, batch_id: str, edit_msg=None):
    db = message._client.mongodb
    batch_data = await db.db["recent_batches"].find_one({"batch_id": batch_id})
    text = _build_panel_text(batch_data)
    markup = _build_panel_markup(batch_id)
    
    if edit_msg: 
        res = await edit_msg.edit_text(text, reply_markup=markup)
    else: 
        res = await message.reply_text(text, reply_markup=markup)
        
    _edit_states[message.from_user.id] = {"batch_id": batch_id, "msg_id": res.id}

# ═══════════════════════════════════════════════════════════
# PART 4 — CALLBACK PROCESSING
# ═══════════════════════════════════════════════════════════

@Client.on_callback_query(filters.regex(r"^pme_(\w+)_(\w+)$"))
async def handle_editor_clicks(client: Client, cq: CallbackQuery):
    action, batch_id = cq.data.split("_")[1], cq.data.split("_")[2]
    admin_id = cq.from_user.id
    
    _edit_states[admin_id] = {"batch_id": batch_id, "action": f"edit_{action}", "msg_id": cq.message.id}
    await cq.answer()
    
    if action == "title": prompt = "<blockquote>📝 ɴᴀʏᴀ ᴛɪᴛʟᴇ ᴛʏᴘᴇ ᴋᴀʀᴋᴇ ʙʜᴇᴊᴇɪɴ:</blockquote>"
    elif action == "caption": prompt = "<blockquote>✍️ ɴᴀʏᴀ ᴄᴀᴘᴛɪᴏɴ ᴛᴇxᴛ ᴛʏᴘᴇ ᴋᴀʀᴋᴇ ʙʜᴇᴊᴇɪɴ:</blockquote>"
    elif action == "banner": prompt = "<blockquote>🖼️ ɴᴀʏᴇ ʙᴀɴɴᴇʀ ᴋᴀ ᴜʀʟ ʏᴀ ᴅɪʀᴇᴄᴛ ᴘʜᴏᴛᴏ sᴇɴᴅ ᴋᴀʀᴇɪɴ:</blockquote>"
    elif action == "button": prompt = "<blockquote>🔗 ʙᴜᴛᴛᴏɴ ᴅᴇᴛᴀɪʟs ɪs ꜰᴏʀᴍᴀᴛ ᴍᴇ ʙʜᴇᴊᴇɪɴ:\n\n<code>Button Text || https://link.com</code></blockquote>"
        
    await cq.message.reply_text(prompt)

@Client.on_callback_query(filters.regex("^pmm_cat_menu$"))
async def pmm_cat_menu(client: Client, cq: CallbackQuery):
    await cq.answer()
    rows = []
    cat_keys = list(CATEGORIES.keys())
    for i in range(0, len(cat_keys), 2):
        row = [InlineKeyboardButton(CATEGORIES[key], callback_data=f"pm_browse_cat_{key}") for key in cat_keys[i:i+2]]
        rows.append(row)
    rows.append([InlineKeyboardButton("‹ ʙᴀᴄᴋ", callback_data="pm_main")])
    await cq.message.edit_text(text="<blockquote>📁 sᴇʟᴇᴄᴛ ᴄᴀᴛᴇɢᴏʀʏ ᴛᴏ ʙʀᴏᴡsᴇ:</blockquote>", reply_markup=InlineKeyboardMarkup(rows))

@Client.on_callback_query(filters.regex(r"^pm_browse_cat_(\w+)$"))
async def pm_browse_cat(client: Client, cq: CallbackQuery):
    cat = cq.data.split("pm_browse_cat_", 1)[1]
    await cq.answer()
    db = client.mongodb
    cursor = db.db["recent_batches"].find({"category": cat, "status": "posted"}).sort("_id", -1).limit(10)
    batches = await cursor.to_list(length=10)

    if batches:
        lines = [f"<blockquote>📂 ᴄᴀᴛᴇɢᴏʀʏ: {CATEGORIES.get(cat, cat)}</blockquote>\n\n__Recent 10 posted batches:__"]
        buttons = []
        for b in batches:
            btn_label = f"📦 {b.get('title', 'Batch')[:20]} [{b.get('post_time', 'N/A')}]"
            buttons.append([InlineKeyboardButton(btn_label, callback_data=f"pm_view_p_#{b.get('batch_id')}")])
    else:
        lines = ["<blockquote>⚠️ ɴᴏ ᴘᴏsᴛs ꜰᴏᴜɴᴅ</blockquote>\n\nForward any channel post directly here to manage it!"]
        buttons = []

    buttons.append([InlineKeyboardButton("‹ ʙᴀᴄᴋ", callback_data="pmm_cat_menu")])
    await cq.message.edit_text(text="\n".join(lines), reply_markup=InlineKeyboardMarkup(buttons))

@Client.on_callback_query(filters.regex(r"^pm_view_p_#(\w+)$"))
async def pm_view_posted_batch(client: Client, cq: CallbackQuery):
    batch_id = cq.data.split("pm_view_p_#")[1]
    await cq.answer()
    await show_edit_panel(cq.message, batch_id, edit_msg=cq.message)

@Client.on_callback_query(filters.regex(r"^pm_full_sync_#(\w+)$"))
async def pm_full_sync_handler(client: Client, cq: CallbackQuery):
    batch_id = cq.data.split("pm_full_sync_#")[1]
    db = client.mongodb
    batch = await db.db["recent_batches"].find_one({"batch_id": batch_id})
    if not batch: return await cq.answer("✗ Batch not found!", show_alert=True)

    category = batch.get("category") or "CUSTOM"
    posted_map = await db.db["posted_message_ids"].find_one({"batch_id": batch_id}) or {}
    msg_ids_map = posted_map.get("channel_message_map", {})

    if not msg_ids_map: return await cq.answer("⚠️ No live active posts found!", show_alert=True)

    await cq.answer("🔄 Pushing updates live...", show_alert=False)
    template = await db.get_post_template(category) or {}
    banner_file_id = batch.get("custom_banner") or template.get("banner_file_id") or ""
    caption = _format_caption("", batch, batch.get("link"))

    buttons = []
    c_text = batch.get("custom_btn_text")
    c_url = batch.get("custom_btn_url")
    if c_text and c_url:
        buttons.append([InlineKeyboardButton(c_text, url=c_url)])
    else:
        tmpl = await db.db["post_templates"].find_one({"category": category})
        if tmpl and tmpl.get("custom_button_text") and tmpl.get("custom_button_url"):
            buttons.append([InlineKeyboardButton(tmpl["custom_button_text"], url=tmpl["custom_button_url"])])
        else:
            buttons.append([InlineKeyboardButton("📥 ᴅᴏᴡɴʟᴏᴀᴅ", url=batch.get("link"))])

    new_markup = InlineKeyboardMarkup(buttons)
    for ch_id_str, msg_id in msg_ids_map.items():
        try:
            if banner_file_id:
                await client.edit_message_media(chat_id=int(ch_id_str), message_id=int(msg_id), media=InputMediaPhoto(media=banner_file_id, caption=caption), reply_markup=new_markup)
            else:
                try: await client.edit_message_text(chat_id=int(ch_id_str), message_id=int(msg_id), text=caption, reply_markup=new_markup)
                except MessageNotModified: await client.edit_message_reply_markup(chat_id=int(ch_id_str), message_id=int(msg_id), reply_markup=new_markup)
        except Exception: pass

    await cq.answer("🚀 Live Edit Success! Channels synchronization complete.", show_alert=True)

@Client.on_callback_query(filters.regex("^pm_fwdcancel$"))
async def on_forward_cancel(client: Client, cq: CallbackQuery):
    _edit_states.pop(cq.from_user.id, None)
    await cq.message.edit_text("<blockquote>❌ ᴏᴘᴇʀᴀᴛɪᴏɴ ᴄʟᴏsᴇᴅ!</blockquote>")