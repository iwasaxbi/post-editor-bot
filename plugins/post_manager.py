import asyncio
import uuid
import re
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

def _build_preview_text(batch_id: str, file_count: int, first_message: Message) -> str:
    caption_preview = ""
    if first_message.caption:
        caption_preview = first_message.caption[:150] + ("…" if len(first_message.caption) > 150 else "")
    elif first_message.text:
        caption_preview = first_message.text[:150] + ("…" if len(first_message.text) > 150 else "")

    return (
        "<blockquote>🆕 ɴᴀʏᴀ ʙᴀᴛᴄʜ ᴅᴇᴛᴇᴄᴛ ʜᴜᴀ!</blockquote>\n\n"
        f"📦 ꜰɪʟᴇs: <code>{file_count}</code>\n"
        f"📝 ᴘʀᴇᴠɪᴇᴡ: {caption_preview if caption_preview else 'No text'}\n\n"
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
    channel_id = first_message.chat.id
    batch_id = str(uuid.uuid4())[:8]
    file_ids = [m.id for m in messages]

    link = await _generate_batch_link(client, channel_id, first_message.id, messages[-1].id)
    db = getattr(client, "mongodb", None)
    if db:
        try:
            await db.db["recent_batches"].update_one(
                {"batch_id": batch_id},
                {"$set": {
                    "batch_id": batch_id,
                    "channel_id": channel_id,
                    "message_ids": file_ids,
                    "first_msg_id": first_message.id,
                    "last_msg_id": messages[-1].id,
                    "file_count": len(messages),
                    "link": link,
                    "status": "pending",
                    "category": None,
                    "selected_channels": [],
                    "title": first_message.caption[:30] if first_message.caption else "No Title"
                }}, upsert=True
            )
        except: pass
            
    await _notify_admins(client, batch_id, first_message, len(messages))

@Client.on_message(filters.channel)
async def detect_new_batch(client: Client, message: Message):
    if message.chat.id not in _get_monitored_channels(client): return
    media_group_id = message.media_group_id
    if media_group_id:
        if media_group_id not in _pending_groups:
            _pending_groups[media_group_id] = {"messages": [], "task": None}
            _pending_groups[media_group_id]["task"] = asyncio.create_task(_finalize_batch(client, media_group_id))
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
        # CATEGORY KO BHI CALLBACK DATA ME DAAL DIYA TAAKI KOI ERROR NA AAYE
        buttons.append([InlineKeyboardButton(
            f"{mark} {title}",
            callback_data=f"pm_ch#{batch_id}#{category}#{ch_id}"
        )])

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
    if not template: template = "{title}"
    values = {key: batch_data.get(key, "N/A") for key in PLACEHOLDERS}
    values["download_link"] = link
    try:
        return template.format(**values)
    except:
        result = template
        for key, val in values.items():
            result = result.replace("{" + key + "}", str(val))
        return result

@Client.on_callback_query(filters.regex(r"^pm_cat#"))
async def on_category_select(client: Client, cq: CallbackQuery):
    _, batch_id, category = cq.data.split("#")
    db = client.mongodb
    
    if db:
        try:
            await db.db["recent_batches"].update_one(
                {"batch_id": batch_id}, {"$set": {"category": category}}
            )
        except: pass

    channels = await db.get_category_channels(category)
    text = f"<blockquote>✓ CATEGORY: {CATEGORIES.get(category, category)}</blockquote>\n⬇️ CHANNEL(S) CHUNO:"
    markup = _build_channel_buttons(batch_id, category, channels, [])
    try:
        if cq.message.caption is not None: await cq.message.edit_caption(text, reply_markup=markup)
        else: await cq.message.edit_text(text, reply_markup=markup)
    except: pass
    await cq.answer()

@Client.on_callback_query(filters.regex(r"^pm_ch#"))
async def on_channel_toggle(client: Client, cq: CallbackQuery):
    # AB PARSING ME CATEGORY DIRECT MIL JAYEGI BUTTON SE
    _, batch_id, category, ch_id = cq.data.split("#")
    ch_id = int(ch_id)
    db = client.mongodb
    
    batch = None
    if db:
        try: batch = await db.db["recent_batches"].find_one({"batch_id": batch_id})
        except: pass
        
    if not batch:
        batch = await db.get_recent_batch(batch_id)

    if not batch:
        # Fallback dictionary bana lenge agar batch object fresh na mile toh safely category load ho sake
        batch = {"category": category, "selected_channels": []}

    # Strictest Check Bypass - Directly use category from callback button data
    if not category:
        category = batch.get("category") or "CUSTOM"

    selected = batch.get("selected_channels", []) or []
    if ch_id in selected: selected.remove(ch_id)
    else: selected.append(ch_id)

    if db:
        try:
            await db.db["recent_batches"].update_one(
                {"batch_id": batch_id},
                {"$set": {"selected_channels": selected, "category": category}},
                upsert=True
            )
        except: pass

    channels = await db.get_category_channels(category)
    markup = _build_channel_buttons(batch_id, category, channels, selected)
    try: await cq.edit_message_reply_markup(markup)
    except: pass
    await cq.answer()

@Client.on_callback_query(filters.regex(r"^pm_back_cat#"))
async def on_back_to_category(client: Client, cq: CallbackQuery):
    _, batch_id = cq.data.split("#")
    markup = _build_category_buttons(batch_id)
    try:
        if cq.message.caption is not None: await cq.message.edit_caption("<blockquote>⬇️ CATEGORY CHUNO:</blockquote>", reply_markup=markup)
        else: await cq.message.edit_text("<blockquote>⬇️ CATEGORY CHUNO:</blockquote>", reply_markup=markup)
    except: pass
    await cq.answer()

@Client.on_callback_query(filters.regex(r"^pm_cancel#"))
async def on_cancel_batch(client: Client, cq: CallbackQuery):
    _, batch_id = cq.data.split("#")
    db = client.mongodb
    try: await db.delete_recent_batch(batch_id)
    except: pass
    try:
        if cq.message.caption is not None: await cq.message.edit_caption("<blockquote>❌ CANCELLED</blockquote>")
        else: await cq.message.edit_text("<blockquote>❌ CANCELLED</blockquote>")
    except: pass
    await cq.answer("Cancelled")

@Client.on_callback_query(filters.regex("^pm_noop$"))
async def on_noop(client: Client, cq: CallbackQuery):
    await cq.answer("Settings me jaa kar pehle is category me channel add karo!", show_alert=True)

@Client.on_callback_query(filters.regex(r"^pm_send#"))
async def on_send_post(client: Client, cq: CallbackQuery):
    _, batch_id = cq.data.split("#")
    db = client.mongodb
    
    batch = None
    if db:
        try: batch = await db.db["recent_batches"].find_one({"batch_id": batch_id})
        except: pass
        
    if not batch:
        return await cq.answer("✗ Batch expire ho gaya ya already posted!", show_alert=True)

    category = batch.get("category")
    selected_channels = batch.get("selected_channels", [])
    link = batch.get("link")

    if not category or not selected_channels:
        return await cq.answer("✗ Category ya Channel select nahi hua!", show_alert=True)

    await cq.answer("⏳ Posting...")
    try:
        if cq.message.caption is not None: await cq.message.edit_caption("<blockquote>⏳ POSTING... PLEASE WAIT</blockquote>")
        else: await cq.message.edit_text("<blockquote>⏳ POSTING... PLEASE WAIT</blockquote>")
    except: pass

    template = await db.get_post_template(category) or {}
    banner_file_id = template.get("banner_file_id") or ""
    caption_format = template.get("caption_format") or "{title}\n\n{synopsis}"
    caption = _format_caption(caption_format, batch, link)
    post_settings = await db.get_post_settings(category) or {}
    
    buttons = []
    custom_btn_added = False
    if db:
        try:
            tmpl = await db.db["post_templates"].find_one({"category": category})
            if tmpl and tmpl.get("custom_button_text") and tmpl.get("custom_button_url"):
                buttons.append([InlineKeyboardButton(tmpl["custom_button_text"], url=tmpl["custom_button_url"])])
                custom_btn_added = True
        except: pass

    if not custom_btn_added:
        buttons.append([InlineKeyboardButton("📥 DOWNLOAD", url=link)])

    download_markup = InlineKeyboardMarkup(buttons)
    posted_count = 0
    failed_channels = []
    channel_message_map = {}

    for ch_id in selected_channels:
        try:
            if banner_file_id:
                sent_msg = await client.send_photo(
                    chat_id=ch_id, photo=banner_file_id, caption=caption, reply_markup=download_markup,
                    disable_notification=not post_settings.get("notify", True), protect_content=post_settings.get("protected", False),
                )
            else:
                sent_msg = await client.send_message(
                    chat_id=ch_id, text=caption, reply_markup=download_markup,
                    disable_notification=not post_settings.get("notify", True), protect_content=post_settings.get("protected", False),
                )
            posted_count += 1
            channel_message_map[str(ch_id)] = sent_msg.id
        except FloodWait as e:
            await asyncio.sleep(e.value if hasattr(e, "value") else e.x)
        except:
            failed_channels.append(str(ch_id))

    if db:
        try:
            await db.db["recent_batches"].update_one({"batch_id": batch_id}, {"$set": {"status": "posted"}})
            if channel_message_map:
                await db.db["posted_message_ids"].update_one({"batch_id": batch_id}, {"$set": {"channel_message_map": channel_message_map}}, upsert=True)
        except: pass

    result_text = f"<blockquote>✓ POSTED TO {posted_count}/{len(selected_channels)} CHANNELS!</blockquote>"
    if failed_channels: result_text += f"\n\n⚠️ FAILED: {', '.join(failed_channels)}"
    
    try:
        if cq.message.caption is not None: await cq.message.edit_caption(result_text)
        else: await cq.message.edit_text(result_text)
    except: pass

# ═══════════════════════════════════════════════════════════
# PART 3 — FORWARD TO LIVE EDIT LOGIC (100% SAFE VIEW COUNT)
# ═══════════════════════════════════════════════════════════

@Client.on_message(filters.private & filters.forwarded)
async def handle_forwarded_post_sync(client: Client, message: Message):
    if message.from_user.id not in getattr(client, "admins", []): return
    if not message.forward_from_chat or message.forward_from_chat.type != "channel":
        return await message.reply_text("❌ Bhai, original channel post forward karo!")

    _edit_states[message.from_user.id] = {
        "chat_id": message.forward_from_chat.id, "msg_id": message.forward_from_message_id,
        "orig_title": (message.caption or message.text or "Forwarded Post")[:40]
    }

    buttons = []
    row = []
    for key, label in CATEGORIES.items():
        row.append(InlineKeyboardButton(label, callback_data=f"pm_fwdcat#{key}"))
        if len(row) == 2:
            buttons.append(row); row = []
    if row: buttons.append(row)
    buttons.append([InlineKeyboardButton("❌ CANCEL", callback_data="pm_fwdcancel")])

    await message.reply_text(
        f"<blockquote>🎯 FORWARDED POST DETECTED!</blockquote>\n\n📢 **Channel:** `{message.forward_from_chat.title}`\n⬇️ Category select karo:",
        reply_markup=InlineKeyboardMarkup(buttons)
    )

@Client.on_callback_query(filters.regex(r"^pm_fwdcat#"))
async def on_forward_category_select(client: Client, cq: CallbackQuery):
    category = cq.data.split("#")[1]
    state = _edit_states.get(cq.from_user.id)
    if not state: return await cq.answer("✗ Session expired!", show_alert=True)

    await cq.message.edit_text("<blockquote>⏳ Applying Template... Please wait.</blockquote>")
    db = client.mongodb
    try:
        template = await db.get_post_template(category) or {}
        banner_file_id = template.get("banner_file_id") or ""
        caption_format = template.get("caption_format") or "{title}\n\nDownload Link: {download_link}"
        
        buttons = []
        custom_btn_added = False
        tmpl = await db.db["post_templates"].find_one({"category": category})
        if tmpl and tmpl.get("custom_button_text") and tmpl.get("custom_button_url"):
            buttons.append([InlineKeyboardButton(tmpl["custom_button_text"], url=tmpl["custom_button_url"])])
            custom_btn_added = True
        
        if not custom_btn_added: buttons.append([InlineKeyboardButton("📥 DOWNLOAD", url="https://t.me")])

        new_markup = InlineKeyboardMarkup(buttons)
        caption = _format_caption(caption_format, {"title": state["orig_title"], "synopsis": "Updated"}, tmpl["custom_button_url"] if custom_btn_added else "https://t.me")

        if banner_file_id:
            await client.edit_message_media(chat_id=state["chat_id"], message_id=state["msg_id"], media=InputMediaPhoto(media=banner_file_id, caption=caption), reply_markup=new_markup)
        else:
            try: await client.edit_message_text(chat_id=state["chat_id"], message_id=state["msg_id"], text=caption, reply_markup=new_markup)
            except MessageNotModified: await client.edit_message_reply_markup(chat_id=state["chat_id"], message_id=state["msg_id"], reply_markup=new_markup)

        _edit_states.pop(cq.from_user.id, None)
        await cq.message.edit_text("🚀 **SUCCESS!!** Post safely update ho gaya hai (Views Safe).")
    except Exception as e:
        await cq.message.edit_text(f"❌ **Error:** `{str(e)}`")

@Client.on_callback_query(filters.regex("^pm_fwdcancel$"))
async def on_forward_cancel(client: Client, cq: CallbackQuery):
    _edit_states.pop(cq.from_user.id, None)
    await cq.message.edit_text("<blockquote>❌ Operation cancelled!</blockquote>")

# ═══════════════════════════════════════════════════════════
# PART 4 — DATABASE BROWSE ENGINE & EMPTY FALLBACK GUIDE
# ═══════════════════════════════════════════════════════════

@Client.on_callback_query(filters.regex("^pmm_cat_menu$"))
async def pmm_cat_menu(client: Client, cq: CallbackQuery):
    rows = []
    cat_keys = list(CATEGORIES.keys())
    for i in range(0, len(cat_keys), 2):
        row = []
        for key in cat_keys[i:i+2]: row.append(InlineKeyboardButton(CATEGORIES[key], callback_data=f"pm_browse_cat_{key}"))
        rows.append(row)
    rows.append([InlineKeyboardButton("‹ BACK", callback_data="pm_main")])
    await cq.message.edit_text(text="<blockquote>📝 POST MANAGER — BROWSE POSTS</blockquote>\n\n__SELECT A CATEGORY:__", reply_markup=InlineKeyboardMarkup(rows))

@Client.on_callback_query(filters.regex(r"^pm_browse_cat_(\w+)$"))
async def pm_browse_cat(client: Client, cq: CallbackQuery):
    cat = cq.data.split("pm_browse_cat_", 1)[1]
    db = client.mongodb
    batches = []
    if db:
        try:
            cursor = db.db["recent_batches"].find({"category": cat, "status": "posted"}).sort("_id", -1).limit(10)
            batches = await cursor.to_list(length=10)
        except: pass

    buttons = []
    if batches:
        lines = [f"<blockquote>📂 CATEGORY: {CATEGORIES.get(cat, cat)}</blockquote>\n\n__Recent 10 posted batches:__"]
        for b in batches:
            buttons.append([InlineKeyboardButton(f"📦 {b.get('title', 'Batch')[:35]}", callback_data=f"pm_view_p_#{b.get('batch_id')}")])
    else:
        lines = [f"<blockquote>📂 CATEGORY: {CATEGORIES.get(cat, cat)}</blockquote>\n\n⚠️ **Is category me koi posted batch nahi mila!**\n\nDirect post forward karke edit kar lo bro!"]
    
    buttons.append([InlineKeyboardButton("‹ BACK", callback_data="pmm_cat_menu")])
    await cq.message.edit_text(text="\n".join(lines), reply_markup=InlineKeyboardMarkup(buttons))

@Client.on_callback_query(filters.regex(r"^pm_view_p_#(\w+)$"))
async def pm_view_posted_batch(client: Client, cq: CallbackQuery):
    batch_id = cq.data.split("pm_view_p_#")[1]
    db = client.mongodb
    batch = await db.db["recent_batches"].find_one({"batch_id": batch_id})
    if not batch: return await cq.answer("✗ Batch not found!", show_alert=True)

    lines = [f"<blockquote>⚙️ MANAGE POSTED BATCH</blockquote>\n\n🆔 **ID:** `{batch_id}`\n📂 **Category:** `{CATEGORIES.get(batch.get('category'), 'Unknown')}`"]
    buttons = [[InlineKeyboardButton("🔄 SAFE SYNC", callback_data=f"pm_full_sync_#{batch_id}")], [InlineKeyboardButton("‹ BACK", callback_data=f"pm_browse_cat_{batch.get('category')}")] ]
    await cq.message.edit_text(text="\n".join(lines), reply_markup=InlineKeyboardMarkup(buttons))

@Client.on_callback_query(filters.regex(r"^pm_full_sync_#(\w+)$"))
async def pm_full_sync_handler(client: Client, cq: CallbackQuery):
    batch_id = cq.data.split("pm_full_sync_#")[1]
    db = client.mongodb
    batch = await db.db["recent_batches"].find_one({"batch_id": batch_id})
    if not batch: return await cq.answer("✗ Batch not found!", show_alert=True)

    posted_map = await db.db["posted_message_ids"].find_one({"batch_id": batch_id}) or {}
    msg_ids_map = posted_map.get("channel_message_map", {})
    if not msg_ids_map: return await cq.answer("⚠️ No active channel post records!", show_alert=True)

    await cq.answer("🔄 Updating posts safely...")
    template = await db.get_post_template(batch.get("category")) or {}
    caption = _format_caption(template.get("caption_format", "{title}"), batch, batch.get("link"))

    buttons = []
    try:
        tmpl = await db.db["post_templates"].find_one({"category": batch.get("category")})
        if tmpl and tmpl.get("custom_button_text") and tmpl.get("custom_button_url"):
            buttons.append([InlineKeyboardButton(tmpl["custom_button_text"], url=tmpl["custom_button_url"])])
    except: pass
    if not buttons: buttons.append([InlineKeyboardButton("📥 DOWNLOAD", url=batch.get("link"))])

    new_markup = InlineKeyboardMarkup(buttons)
    for ch_id_str, msg_id in list(msg_ids_map.items()):
        try:
            if template.get("banner_file_id"):
                await client.edit_message_media(chat_id=int(ch_id_str), message_id=int(msg_id), media=InputMediaPhoto(media=template["banner_file_id"], caption=caption), reply_markup=new_markup)
            else:
                try: await client.edit_message_text(chat_id=int(ch_id_str), message_id=int(msg_id), text=caption, reply_markup=new_markup)
                except MessageNotModified: await client.edit_message_reply_markup(chat_id=int(ch_id_str), message_id=int(msg_id), reply_markup=new_markup)
        except: pass
    await cq.answer("🚀 Safe Sync Complete!", show_alert=True)