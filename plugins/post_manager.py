import asyncio
from datetime import datetime
from pyrogram import Client, filters
from pyrogram.types import Message, InlineKeyboardMarkup, InlineKeyboardButton, CallbackQuery, InputMediaPhoto
from pyrogram.errors import MessageNotModified

# Active sessions ko track karne ke liye state dictionary
_edit_states = {}

# ═══════════════════════════════════════════════════════════
# PART 1 — LIVE DISPATCH & PANEL TEXT BUILDERS
# ═══════════════════════════════════════════════════════════

def _build_panel_text(b: dict) -> str:
    caption_snippet = b.get('custom_caption', 'ɴᴏ ᴄᴀᴘᴛɪᴏɴ')
    if len(caption_snippet) > 300:
        caption_snippet = caption_snippet[:300] + "..."
        
    return (
        "<blockquote>⚙️ ᴍᴀɴᴀɢᴇ ᴘᴏsᴛᴇᴅ ᴍᴇssᴀɢᴇ</blockquote>\n\n"
        f"📝 **ᴛɪᴛʟᴇ:** `{b.get('title', 'None')}`\n"
        f"🕒 **ᴘᴏsᴛ ᴛɪᴍɪɴɢ:** `{b.get('post_time', 'Unknown')}`\n"
        f"🆔 **ᴍᴇssᴀɢᴇ ɪᴅ:** `{b.get('msg_id', 'None')}`\n\n"
        f"💬 **ᴄᴀᴘᴛɪᴏɴ ᴘʀᴇᴠɪᴇᴡ:**\n`{caption_snippet}`\n\n"
        "__⚙️ ᴇᴅɪᴛ ᴘᴀʀᴀᴍᴇᴛᴇʀs ʙᴇʟᴏᴡ ᴛᴏ sʏɴᴄ ᴄʜᴀɴɴᴇʟ ᴘᴏsᴛ ʟɪᴠᴇ__"
    )

def _build_panel_markup(msg_id: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("📝 ᴇᴅɪᴛ ᴛɪᴛʟᴇ", callback_data=f"pme_title_{msg_id}"),
         InlineKeyboardButton("🖼️ ᴇᴅɪᴛ ʙᴀɴɴᴇʀ", callback_data=f"pme_banner_{msg_id}")],
        [InlineKeyboardButton("✍️ ᴇᴅɪᴛ ᴄᴀᴘᴛɪᴏɴ", callback_data=f"pme_caption_{msg_id}"),
         InlineKeyboardButton("🔗 ᴇᴅɪᴛ ᴜʀʟ ʙᴛɴs", callback_data=f"pme_button_{msg_id}")],
        [InlineKeyboardButton("🔄 ᴀᴘᴘʟʏ sᴀꜰᴇ sʏɴᴄ ɴᴏᴡ", callback_data=f"pme_sync_{msg_id}")],
        [InlineKeyboardButton("‹ ʙᴀᴄᴋ", callback_data="pm_home"),
         InlineKeyboardButton("🏠 ʜᴏᴍᴇ", callback_data="pm_home")]
    ])

# ═══════════════════════════════════════════════════════════
# PART 2 — FORWARD DETECTION (NO BATCH SYSTEM)
# ═══════════════════════════════════════════════════════════

@Client.on_message(filters.private & (filters.forwarded or filters.incoming))
async def handle_direct_forward(client: Client, message: Message):
    admins = getattr(client, "admins", [])
    if message.from_user.id not in admins: return

    chat_id, msg_id = None, None
    
    # Check if message is directly forwarded from a channel
    if message.forward_from_chat and message.forward_from_chat.type == "channel":
        chat_id = message.forward_from_chat.id
        msg_id = message.forward_from_message_id
    # Check if it's a telegram post link
    elif message.text and ("t.me/" in message.text):
        parts = message.text.split("/")
        if len(parts) >= 5:
            try:
                chat_id = parts[-2]
                msg_id = int(parts[-1].split("?")[0])
                if chat_id.isdigit(): chat_id = int(f"-100{chat_id}")
            except: pass

    # If it is an input text response for an active editing state
    if not chat_id or not msg_id:
        if not message.text or message.text.startswith("/"): return
        
        state = _edit_states.get(message.from_user.id)
        if state and state.get("action"):
            action = state["action"]
            target_msg_id = state["target_msg_id"]
            db = client.mongodb
            
            # Fetch current data
            data = await db.db["live_edits"].find_one({"msg_id": target_msg_id}) or {}
            
            if action == "edit_title":
                data["title"] = message.text
            elif action == "edit_caption":
                data["custom_caption"] = message.text
            elif action == "edit_banner":
                data["custom_banner"] = message.photo.file_id if message.photo else message.text
            elif action == "edit_button":
                # Multiple buttons handling (Line separated)
                lines = message.text.split("\n")
                valid_buttons = []
                for line in lines:
                    if "||" in line:
                        b_txt, b_url = line.split("||", 1)
                        valid_buttons.append({"text": b_txt.strip(), "url": b_url.strip()})
                data["custom_buttons"] = valid_buttons

            await db.db["live_edits"].update_one({"msg_id": target_msg_id}, {"$set": data}, upsert=True)
            
            # User ke input message ko instantly delete (Clean Chat)
            try: await message.delete()
            except: pass
            
            # Clear input action state but preserve reference
            _edit_states[message.from_user.id] = {"target_msg_id": target_msg_id}
            
            # Main panel ko refresh karke wapas updated values dikhana
            try:
                await client.edit_message_text(
                    chat_id=message.chat.id,
                    message_id=state["panel_msg_id"],
                    text=_build_panel_text(data),
                    reply_markup=_build_panel_markup(target_msg_id)
                )
            except: pass
        return

    # Naye forward message ko database me setup karna
    db = client.mongodb
    post_time = datetime.now().strftime("%I:%M %p")
    raw_caption = message.caption or message.text or "ɴᴏ ᴄᴀᴘᴛɪᴏɴ"
    title = raw_caption[:40].replace("\n", " ")
    
    unique_key = f"{chat_id}_{msg_id}"
    
    post_data = {
        "msg_id": unique_key,
        "chat_id": chat_id,
        "live_msg_id": msg_id,
        "title": title,
        "custom_caption": raw_caption,
        "post_time": post_time,
        "custom_banner": "",
        "custom_buttons": []
    }
    
    await db.db["live_edits"].update_one({"msg_id": unique_key}, {"$set": post_data}, upsert=True)
    
    # Direct main panel send karna
    res = await message.reply_text(
        text=_build_panel_text(post_data),
        reply_markup=_build_panel_markup(unique_key)
    )
    
    # Session set karna track rakhne ke liye
    _edit_states[message.from_user.id] = {"target_msg_id": unique_key, "panel_msg_id": res.id}

# ═══════════════════════════════════════════════════════════
# PART 3 — MINIMALIST CALLBACK HANDLERS
# ═══════════════════════════════════════════════════════════

@Client.on_callback_query(filters.regex(r"^pme_(\w+)_(.+)$"))
async def on_panel_click(client: Client, cq: CallbackQuery):
    action = cq.match.group(1)
    target_msg_id = cq.match.group(2)
    admin_id = cq.from_user.id
    
    if action == "sync":
        await cq.answer("🔄 sʏɴᴄɪɴɢ...", show_alert=False)
        db = client.mongodb
        data = await db.db["live_edits"].find_one({"msg_id": target_msg_id})
        if not data: return await cq.answer("❌ ᴅᴀᴛᴀ ɴᴏᴛ ꜰᴏᴜɴᴅ!", show_alert=True)
        
        chat_id = data["chat_id"]
        live_msg_id = data["live_msg_id"]
        caption = data["custom_caption"]
        banner = data["custom_banner"]
        custom_btns = data.get("custom_buttons", [])
        
        # Build Inline Keyboards dynamically (Future proof multiple rows support)
        buttons = []
        if custom_btns:
            for btn in custom_btns:
                buttons.append([InlineKeyboardButton(btn["text"], url=btn["url"])])
        else:
            # Default button template fallback if empty
            buttons.append([InlineKeyboardButton("📥 ᴅᴏᴡɴʟᴏᴀᴅ", url=f"https://t.me/c/{str(chat_id)[4:]}/{live_msg_id}")])
            
        markup = InlineKeyboardMarkup(buttons)
        
        try:
            if banner:
                await client.edit_message_media(
                    chat_id=chat_id,
                    message_id=live_msg_id,
                    media=InputMediaPhoto(media=banner, caption=caption),
                    reply_markup=markup
                )
            else:
                try:
                    await client.edit_message_text(chat_id=chat_id, message_id=live_msg_id, text=caption, reply_markup=markup)
                except MessageNotModified:
                    await client.edit_message_reply_markup(chat_id=chat_id, message_id=live_msg_id, reply_markup=markup)
            await cq.answer("🚀 ʟɪᴠᴇ sʏɴᴄ sᴜᴄᴄᴇssꜰᴜʟ!", show_alert=True)
        except Exception as e:
            await cq.answer(f"❌ sʏɴᴄ ꜰᴀɪʟᴇᴅ: {str(e)[:40]}", show_alert=True)
        return

    # Setting up the state for input mode
    _edit_states[admin_id] = {
        "target_msg_id": target_msg_id,
        "panel_msg_id": cq.message.id,
        "action": f"edit_{action}"
    }
    await cq.answer()
    
    # In-Place text swapping for pure official minimal look
    prompts = {
        "title": "<blockquote>⌨️ ᴘʟᴇᴀsᴇ sᴇɴᴅ ʏᴏᴜʀ ɴᴇᴡ ᴛɪᴛʟᴇ...</blockquote>",
        "caption": "<blockquote>⌨️ ᴘʟᴇᴀsᴇ sᴇɴᴅ ʏᴏᴜʀ ɴᴇᴡ ᴄᴀᴘᴛɪᴏɴ...</blockquote>",
        "banner": "<blockquote>🖼️ ᴘʟᴇᴀsᴇ sᴇɴᴅ ʏᴏᴜʀ ɴᴇᴡ ʙᴀɴɴᴇʀ ᴘʜᴏᴛᴏ ᴏʀ ᴜʀʟ...</blockquote>",
        "button": "<blockquote>🔗 ᴘʟᴇᴀsᴇ sᴇɴᴅ ᴜʀʟ ʙᴜᴛᴛᴏɴs ɪɴ ꜰᴏʀᴍᴀᴛ:\n\n<code>Text 1 || Link 1\nText 2 || Link 2</code></blockquote>"
    }
    
    cancel_markup = InlineKeyboardMarkup([[InlineKeyboardButton("‹ ʙᴀᴄᴋ ᴛᴏ ᴍᴇɴᴜ", callback_data=f"pme_cancel_{target_msg_id}")]])
    await cq.message.edit_text(text=prompts.get(action, "<blockquote>⌨️ ᴘʟᴇᴀsᴇ sᴇɴᴅ...</blockquote>"), reply_markup=cancel_markup)

@Client.on_callback_query(filters.regex(r"^pme_cancel_(.+)$"))
async def on_input_cancel(client: Client, cq: CallbackQuery):
    target_msg_id = cq.match.group(1)
    _edit_states.pop(cq.from_user.id, None)
    await cq.answer()
    
    db = client.mongodb
    data = await db.db["live_edits"].find_one({"msg_id": target_msg_id}) or {}
    await cq.message.edit_text(text=_build_panel_text(data), reply_markup=_build_panel_markup(target_msg_id))

@Client.on_callback_query(filters.regex("^pm_home$"))
async def on_home_click(client: Client, cq: CallbackQuery):
    _edit_states.pop(cq.from_user.id, None)
    await cq.answer()
    # Main menu layout call setup here
    await cq.message.edit_text("<blockquote>🏠 ᴡᴇʟᴄᴏᴍᴇ ʙᴀᴄᴋ ᴛᴏ ʜᴏᴍᴇ ᴍᴇɴᴜ</blockquote>")