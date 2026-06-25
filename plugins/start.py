from helper.helper_func import *
from pyrogram import Client, filters
from pyrogram.types import Message, InlineKeyboardMarkup, InlineKeyboardButton, CallbackQuery
from pyrogram.errors import FloodWait
import asyncio
from config import MSG_EFFECT, OWNER_ID
from plugins.shortner import get_short

# ===============================================================
# BOSS MODE ACTIVATED - START PLUGIN
# ===============================================================

@Client.on_message(filters.command('start') & filters.private)
@force_sub
async def start_command(client: Client, message: Message):
    user_id = message.from_user.id
    
    # BOSS GREETING
    if user_id in client.admins or user_id == OWNER_ID:
        await message.reply("✨ **ᴡᴇʟᴄᴏᴍᴇ ʙᴀᴄᴋ, ʙᴏss!** 👑\n⚙️ **sʏsᴛᴇᴍ ɪs ᴏᴘᴇʀᴀᴛɪɴɢ ᴀᴛ ᴘᴇᴀᴋ ᴇꜰꜰɪᴄɪᴇɴᴄʏ.**")

    if not await client.mongodb.present_user(user_id):
        try: await client.mongodb.add_user(user_id)
        except: pass
    
    if await client.mongodb.is_banned(user_id):
        return await message.reply("**⛔ Access Denied: You are banned.**")

    text = message.text
    if len(text) > 7:
        try:
            original_payload = text.split(" ", 1)[1]
            base64_string = original_payload
            is_short_link = base64_string.startswith("yu3elk")
            if is_short_link: base64_string = base64_string[6:-1]
        except: return await message.reply("⚠️ Invalid format.")

        if not await client.mongodb.is_pro(user_id) and user_id != OWNER_ID and not is_short_link and getattr(client, 'shortner_enabled', True):
            short_link = get_short(f"https://t.me/{client.username}?start=yu3elk{base64_string}7", client)
            await client.send_photo(message.chat.id, client.messages.get("SHORT_PIC", ""), 
                caption=client.messages.get("SHORT_MSG", ""),
                reply_markup=InlineKeyboardMarkup([
                    [InlineKeyboardButton("• ᴏᴘᴇɴ ʟɪɴᴋ", url=short_link), InlineKeyboardButton("ᴛᴜᴛᴏʀɪᴀʟ •", url=getattr(client, 'tutorial_link', "https://t.me/How_to_Download_7x/26"))],
                    [InlineKeyboardButton("• ɢᴇᴛ ᴘʀᴇᴍɪᴜᴍ •", url="https://t.me/PROAXBI")]
                ]))
            return

        # GLASSY ANIMATION
        temp_msg = await message.reply("🔮 **ɪɴɪᴛɪᴀᴛɪɴɢ ᴠᴀᴜʟᴛ...**")
        await asyncio.sleep(0.4)
        await temp_msg.edit("🔮 **ɪɴɪᴛɪᴀᴛɪɴɢ ᴠᴀᴜʟᴛ...**\n⚙️ **ꜰᴇᴛᴄʜɪɴɢ ᴇɴᴄʀʏᴘᴛᴇᴅ ᴅᴀᴛᴀ.**")
        
        # [ID Decoding logic - Wahi purana paste kar do]
        
        await temp_msg.delete()
        
        # Copying loop
        yugen_msgs = []
        for msg in messages:
            caption = client.messages.get('CAPTION', '').format(previouscaption=msg.caption.html if msg.caption else msg.document.file_name) if client.messages.get('CAPTION') else (msg.caption.html if msg.caption else "")
            try:
                copied_msg = await client.copy_message(chat_id=user_id, from_chat_id=msg.chat.id, message_id=msg.id, caption=caption, reply_markup=msg.reply_markup if not client.disable_btn else None, protect_content=client.protect)
                yugen_msgs.append(copied_msg)
            except FloodWait as e: await asyncio.sleep(e.x)
        
        if yugen_msgs and client.auto_del > 0:
            asyncio.create_task(batch_auto_del_notification(client.username, yugen_msgs, client.auto_del, original_payload, user_id, client))
        return

    # NORMAL START UI
    buttons = [[InlineKeyboardButton("• ʜᴇʟᴘ •", callback_data="about"), InlineKeyboardButton("• ᴄʟᴏsᴇ •", callback_data='close')]]
    if user_id in client.admins or user_id == OWNER_ID:
        buttons.insert(0, [InlineKeyboardButton("⛩️ sᴇᴛᴛɪɴɢs ⛩️", callback_data="open_settings_panel")])

    photo = client.messages.get("START_PHOTO", "")
    start_caption = f"ʜᴇʟʟᴏ {message.from_user.mention} 🍷🍂,\n\n<blockquote>**ɪ'ᴍ ʏᴏᴜʀ ᴘʀɪᴠᴀᴛᴇ ʟɪɴᴋs sʜᴀʀᴇ ʙᴏᴛ.**</blockquote>\n\n<blockquote>**❝sᴀꜰᴇɢᴜᴀʀᴅɪɴɢ ʏᴏᴜʀ ᴄᴏɴᴛᴇɴᴛ ᴡɪᴛʜ ᴘʀᴇᴄɪsɪᴏɴ.❞**</blockquote>\n\n<blockquote>— **ᴘᴏᴡᴇʀᴇᴅ ʙʏ ᴀxʙɪ** 🥂</blockquote>"

    if photo: await client.send_photo(message.chat.id, photo, caption=start_caption, message_effect_id=MSG_EFFECT, reply_markup=InlineKeyboardMarkup(buttons))
    else: await client.send_message(message.chat.id, text=start_caption, message_effect_id=MSG_EFFECT, reply_markup=InlineKeyboardMarkup(buttons))

# ===============================================================
# SETTINGS PANEL (BOSS MODE)
# ===============================================================

@Client.on_callback_query(filters.regex(r'^open_settings_panel$'))
async def settings_callback(client, callback_query):
    if callback_query.from_user.id not in client.admins and callback_query.from_user.id != OWNER_ID:
        return await callback_query.answer("⛔ ᴘᴇʀᴍɪssɪᴏɴ ᴅᴇɴɪᴇᴅ: ᴇxᴄʟᴜsɪᴠᴇʟʏ ꜰᴏʀ ᴀxʙɪ.", show_alert=True)
    
    shortner_status = "🟢 ᴇɴᴀʙʟᴇᴅ" if getattr(client, 'shortner_enabled', True) else "🔴 ᴅɪsᴀʙʟᴇᴅ"
    protect_status = "🟢 ᴏɴ" if getattr(client, 'protect', False) else "🔴 ᴏꜰꜰ"
    auto_del_time = f"⏱️ {client.auto_del}s" if getattr(client, 'auto_del', 0) > 0 else "🔴 ᴏꜰꜰ"

    settings_text = (
        "✨ **ᴡᴇʟᴄᴏᴍᴇ ʙᴀᴄᴋ, ʙᴏss!** 👑\n\n"
        "⛩️ **ᴍᴀsᴛᴇʀ sᴇᴛᴛɪɴɢs ᴘᴀɴᴇʟ** ⛩️\n\n"
        f"● **sʜᴏʀᴛᴇɴᴇʀ :** {shortner_status}\n"
        f"● **ꜰɪʟᴇ ᴘʀᴏᴛᴇᴄᴛ :** {protect_status}\n"
        f"● **ᴀᴜᴛᴏ ᴅᴇʟᴇᴛᴇ :** {auto_del_time}"
    )
    buttons = [
        [InlineKeyboardButton("• sʜᴏʀᴛᴇɴᴇʀ •", callback_data="toggle_shortner"), InlineKeyboardButton("• ᴘʀᴏᴛᴇᴄᴛ •", callback_data="toggle_protect")],
        [InlineKeyboardButton("• ʙᴀᴄᴋ ᴛᴏ ᴍᴇɴᴜ •", callback_data="back_to_start")]
    ]
    await callback_query.message.edit_text(text=settings_text, reply_markup=InlineKeyboardMarkup(buttons))

@Client.on_callback_query(filters.regex(r'^toggle_shortner$|^toggle_protect$'))
async def toggles_callback(client, callback_query):
    # Boss access check
    if callback_query.from_user.id not in client.admins and callback_query.from_user.id != OWNER_ID:
        return await callback_query.answer("⛔ ᴘᴇʀᴍɪssɪᴏɴ ᴅᴇɴɪᴇᴅ: ᴇxᴄʟᴜsɪᴠᴇʟʏ ꜰᴏʀ ᴀxʙɪ.", show_alert=True)
    
    # Logic wahi rahega, bas refresh call kar dena
    # ... (Toggle Logic)