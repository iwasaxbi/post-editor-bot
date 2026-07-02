import asyncio
import uuid
from pyrogram import Client, filters
from pyrogram.types import Message, InlineKeyboardMarkup, InlineKeyboardButton, CallbackQuery, InputMediaPhoto
from pyrogram.errors import FloodWait, MessageNotModified
from helper.helper_func import encode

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

_pending_groups = {}
DEBOUNCE_SECONDS = 3
_edit_states = {}  # User inputs/sessions track karne ke liye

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

def _build_preview_text(batch_id: str, file_count: int, first_message: Message) -> str:
    caption_preview = ""
    if first_message.caption:
        caption_preview = first_message.caption[:150]
    elif first_message.text:
        caption_preview = first_message.text[:150]

    return (
        "<blockquote>🆕 ɴᴀʏᴀ ʙᴀᴛᴄʜ ᴅᴇᴛᴇᴄᴛ ʜᴜᴀ!</blockquote>\n\n"
        f"📦 ꜰɪʟᴇs: <code>{file_count}</code>\n"
        f"📝 ᴘʀᴇᴠɪᴇᴡ: {caption_preview or 'No Text'}\n\n"
        "⬇️ ᴀᴀɢᴇ ʙᴀᴅʜɴᴇ ᴋᴇ ʟɪʏᴇ ᴄᴀᴛᴇɢᴏʀʏ ᴄʜᴜɴᴏ:"
    )

def _build_category_buttons(batch_id: str) -> InlineKeyboardMarkup:
    buttons = []
    row = []
    for key, label in CATEGORIES.items():
        row.append(InlineKeyboardButton(label, callback_data=f"pm_cat#{batch_id}#{key}"))
        if len(row) == 2:
            buttons.append(row)
            row = []
    if row: buttons.append(row)
    buttons.append([InlineKeyboardButton("❌ ᴄᴀɴᴄᴇʟ", callback_data=f"pm_cancel#{batch_id}")])
    return InlineKeyboardMarkup(buttons)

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
    title = first_message.caption[:30] if first_message.caption else (first_message.text[:30] if first_message.text else "No Title")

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
                "custom_caption": "",
                "custom_btn_text": "",
                "custom_btn_url": ""
            }},
            upsert=True
        )
            
    await _notify_admins(client, batch_id, first_message, len(messages))

@Client.on_message(filters.channel)
async def detect_new_batch(client: Client, message: Message):
    monitored_channels = _get_monitored_channels(client)
    if message.chat.id not in monitored_channels: return

    media_group_id = message.media_group_id
    if media_group_id:
        if media_group_id not in _pending_groups:
            _pending_groups[media_group_id] = {"messages": [], "task": None}
            task = asyncio.create_task(_finalize_batch(client, media_group_id))
            _pending_groups[media_group_id]["task"] = task
        _pending_groups[media_group_id]["messages"].append(message)
    else:
        fake_group_id = f"single_{message.chat.id}_{message.id}"
        _pending_groups[fake_group_id] = {"messages": [message], "task": None}
        asyncio.create_task(_finalize_batch(client, fake_group_id))

# ═══════════════════════════════════════════════════════════
# PART 2 — NEW POSTS DISPATCH & BUTTON CLICKS HANDLING
# ═══════════════════════════════════════════════════════════

PLACEHOLDERS = ["title", "status", "episodes", "quality", "audio", "genres", "synopsis"]

def _build_channel_buttons(batch_id: str, category: str, channels: list, selected: list) -> InlineKeyboardMarkup:
    buttons = []
    for ch in channels:
        ch_id = ch["channel_id"]
        title = ch.get("title") or ch.get("name") or str(ch_id)
        mark = "✅" if ch_id in selected else "⬜"
        buttons.append([InlineKeyboardButton(f"{mark} {title}", callback_data=f"pm_ch#{batch_id}#{ch_id}")])

    if not channels:
        buttons.append([InlineKeyboardButton("⚠️ Is category me koi channel nahi", callback_data="pm_noop")])

    footer = []
    if selected:
        footer.append(InlineKeyboardButton("✅ SEND", callback_data=f"pm_send#{batch_id}"))
    footer.append(InlineKeyboardButton("⬅️ ʙᴀᴄᴋ", callback_data=f"pm_back_cat#{batch_id}"))
    footer.append(InlineKeyboardButton("❌ ᴄᴀɴᴄᴇʟ", callback_data=f"pm_cancel#{batch_id}"))
    buttons.append(footer)
    return InlineKeyboardMarkup(buttons)

def _format_caption(template: str, batch_data: dict, link: str) -> str:
    # If custom caption is manually injected by admin, use it directly
    if batch_data.get("custom_caption"):
        return batch_data["custom_caption"]
        
    if not template: template = "{title}"
    values = {key: batch_data.get(key, "N/A") for key in PLACEHOLDERS}
    values["download_link"] = link
    result = template
    for key, val in values.items():
        result = result.replace("{" + key + "}", str(val))
    return result

@Client.on_callback_query(filters.regex(r"^pm_cat#"))
async def on_category_select(client: Client, cq: CallbackQuery):
    _, batch_id, category = cq.data.split("#")
    db = client.mongodb
    if db:
        await db.db["recent_batches"].update_one({"batch_id": batch_id}, {"$set": {"category": category}})

    channels = await db.get_category_channels(category)
    label = CATEGORIES.get(category, category)
    text = f"<blockquote>✓ CATEGORY: {label}</blockquote>\n⬇️ CHANNEL(S) CHUNO:"
    markup = _build_channel_buttons(batch_id, category, channels, [])
    try:
        if cq.message.caption: await cq.message.edit_caption(text, reply_markup=markup)
        else: await cq.message.edit_text(text, reply_markup=markup)
    except: pass
    await cq.answer()

@Client.on_callback_query(filters.regex(r"^pm_ch#"))
async def on_channel_toggle(client: Client, cq: CallbackQuery):
    _, batch_id, ch_id = cq.data.split("#")
    ch_id = int(ch_id)
    db = client.mongodb
    batch = await db.db["recent_batches"].find_one({"batch_id": batch_id})

    if not batch: return await cq.answer("✗ Batch data not found!", show_alert=True)
    category = batch.get("category")
    selected = batch.get("selected_channels", []) or []
    
    if ch_id in selected: selected.remove(ch_id)
    else: selected.append(ch_id)

    await db.db["recent_batches"].update_one({"batch_id": batch_id}, {"$set": {"selected_channels": selected}})
    channels = await db.get_category_channels(category)
    markup = _build_channel_buttons(batch_id, category, channels, selected)
    try: await cq.edit_message_reply_markup(markup)
    except: pass
    await cq.answer()

@Client.on_callback_query(filters.regex(r"^pm_send#"))
async def on_send_post(client: Client, cq: CallbackQuery):
    _, batch_id = cq.data.split("#")
    db = client.mongodb
    batch = await db.db["recent_batches"].find_one({"batch_id": batch_id})

    if not batch: return await cq.answer("✗ Batch expired!", show_alert=True)
    category = batch.get("category")
    selected_channels = batch.get("selected_channels", [])
    link = batch.get("link")

    await cq.answer("⏳ Posting...")
    template = await db.get_post_template(category) or {}
    banner_file_id = batch.get("custom_banner") or template.get("banner_file_id") or ""
    caption_format = template.get("caption_format") or "{title}\n\n{synopsis}"
    caption = _format_caption(caption_format, batch, link)

    buttons = []
    # Check custom overrides first
    c_text = batch.get("custom_btn_text")
    c_url = batch.get("custom_btn_url")
    if c_text and c_url:
        buttons.append([InlineKeyboardButton(c_text, url=c_url)])
    else:
        tmpl = await db.db["post_templates"].find_one({"category": category})
        if tmpl and tmpl.get("custom_button_text") and tmpl.get("custom_button_url"):
            buttons.append([InlineKeyboardButton(tmpl["custom_button_text"], url=tmpl["custom_button_url"])])
        else:
            buttons.append([InlineKeyboardButton("📥 DOWNLOAD", url=link)])

    download_markup = InlineKeyboardMarkup(buttons)
    channel_message_map = {}

    for ch_id in selected_channels:
        try:
            if banner_file_id:
                sent_msg = await client.send_photo(chat_id=ch_id, photo=banner_file_id, caption=caption, reply_markup=download_markup)
            else:
                sent_msg = await client.send_message(chat_id=ch_id, text=caption, reply_markup=download_markup)
            channel_message_map[str(ch_id)] = sent_msg.id
        except Exception: pass

    await db.db["recent_batches"].update_one({"batch_id": batch_id}, {"$set": {"status": "posted"}})
    await db.db["posted_message_ids"].update_one({"batch_id": batch_id}, {"$set": {"channel_message_map": channel_message_map}}, upsert=True)
    await cq.message.edit_text("<blockquote>✓ POSTED SUCCESSFULLY!</blockquote>")

# ═══════════════════════════════════════════════════════════
# PART 3 — FORWARD TO LIVE EDIT LOGIC & MANUAL CONTROL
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
                    return await message.reply_text("❌ Galat format! Text `Button Text || Link` format me bhejein.")

            _edit_states[message.from_user.id] = {"batch_id": batch_id}
            return await message.reply_text("<blockquote>✅ Value Saved! Go back to Menu and Apply Sync.</blockquote>")
        return

    batch_id = f"fwd_{msg_id}"
    db = client.mongodb
    
    await db.db["recent_batches"].update_one(
        {"batch_id": batch_id},
        {"$set": {
            "batch_id": batch_id,
            "channel_id": chat_id,
            "status": "posted",
            "title": (message.caption or message.text or "Live Post")[:30],
            "custom_caption": message.caption or message.text or "",
            "link": f"https://t.me/c/{str(chat_id)[4:]}/{msg_id}"
        }}, upsert=True
    )
    
    await db.db["posted_message_ids"].update_one(
        {"batch_id": batch_id},
        {"$set": {"channel_message_map": {str(chat_id): msg_id}}}, upsert=True
    )

    _edit_states[message.from_user.id] = {"batch_id": batch_id}
    await show_edit_panel(message, batch_id)

async def show_edit_panel(message: Message, batch_id: str, edit_msg=None):
    buttons = [
        [InlineKeyboardButton("📝 EDIT TITLE", callback_data=f"pme_title_{batch_id}"),
         InlineKeyboardButton("🖼️ EDIT BANNER", callback_data=f"pme_banner_{batch_id}")],
        [InlineKeyboardButton("✍️ EDIT CAPTION", callback_data=f"pme_caption_{batch_id}"),
         InlineKeyboardButton("🔗 EDIT URL BTNS", callback_data=f"pme_button_{batch_id}")],
        [InlineKeyboardButton("🔄 APPLY SAFE SYNC NOW", callback_data=f"pm_full_sync_#{batch_id}")],
        [InlineKeyboardButton("❌ BACK / CLOSE", callback_data="pm_fwdcancel")]
    ]
    text = (
        "<blockquote>⚙️ MANAGE POSTED BATCH</blockquote>\n\n"
        f"🆔 **ID:** `#{batch_id}`\n\n"
        "__Niche diye gaye parameters ko edit karke live channel posts ko update karein bina counts gawaye!__"
    )
    if edit_msg: await edit_msg.edit_text(text, reply_markup=InlineKeyboardMarkup(buttons))
    else: await message.reply_text(text, reply_markup=InlineKeyboardMarkup(buttons))

# ═══════════════════════════════════════════════════════════
# PART 4 — DATABASE BROWSE & INTERACTIVE CALLBACKS
# ═══════════════════════════════════════════════════════════

@Client.on_callback_query(filters.regex(r"^pme_(\w+)_(\w+)$"))
async def handle_editor_clicks(client: Client, cq: CallbackQuery):
    action, batch_id = cq.data.split("_")[1], cq.data.split("_")[2]
    admin_id = cq.from_user.id
    
    _edit_states[admin_id] = {"batch_id": batch_id, "action": f"edit_{action}"}
    await cq.answer()
    
    if action == "title":
        prompt = "<blockquote>📝 Naya Title type karke bhejein:</blockquote>"
    elif action == "caption":
        prompt = "<blockquote>✍️ Naya Caption text type karke bhejein:</blockquote>"
    elif action == "banner":
        prompt = "<blockquote>🖼️ Naye Banner ka URL ya direct Photo yahan send karein:</blockquote>"
    elif action == "button":
        prompt = "<blockquote>🔗 Button details is format me bhejein:\n\n<code>Button Text || https://link.com</code></blockquote>"
        
    await cq.message.reply_text(prompt)

@Client.on_callback_query(filters.regex("^pmm_cat_menu$"))
async def pmm_cat_menu(client: Client, cq: CallbackQuery):
    await cq.answer()
    rows = []
    cat_keys = list(CATEGORIES.keys())
    for i in range(0, len(cat_keys), 2):
        row = [InlineKeyboardButton(CATEGORIES[key], callback_data=f"pm_browse_cat_{key}") for key in cat_keys[i:i+2]]
        rows.append(row)
    rows.append([InlineKeyboardButton("‹ BACK", callback_data="pm_main")])
    await cq.message.edit_text(text="<blockquote>📁 SELECT CATEGORY TO BROWSE:</blockquote>", reply_markup=InlineKeyboardMarkup(rows))

@Client.on_callback_query(filters.regex(r"^pm_browse_cat_(\w+)$"))
async def pm_browse_cat(client: Client, cq: CallbackQuery):
    cat = cq.data.split("pm_browse_cat_", 1)[1]
    await cq.answer()
    db = client.mongodb
    cursor = db.db["recent_batches"].find({"category": cat, "status": "posted"}).sort("_id", -1).limit(10)
    batches = await cursor.to_list(length=10)

    if batches:
        lines = [f"<blockquote>📂 CATEGORY: {CATEGORIES.get(cat, cat)}</blockquote>\n\n__Recent 10 posted batches:__"]
        buttons = [[InlineKeyboardButton(f"📦 {b.get('title', 'Batch')[:30]}", callback_data=f"pm_view_p_#{b.get('batch_id')}")] for b in batches]
    else:
        lines = ["<blockquote>⚠️ NO POSTS FOUND</blockquote>\n\nForward any channel post directly here to manage it!"]
        buttons = []

    buttons.append([InlineKeyboardButton("‹ BACK", callback_data="pmm_cat_menu")])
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
    caption_format = template.get("caption_format") or "{title}\n\n{synopsis}"
    caption = _format_caption(caption_format, batch, batch.get("link"))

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
            buttons.append([InlineKeyboardButton("📥 DOWNLOAD", url=batch.get("link"))])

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
    await cq.message.edit_text("<blockquote>❌ Operation closed!</blockquote>")