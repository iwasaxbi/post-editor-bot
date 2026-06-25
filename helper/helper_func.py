import base64
import re
import asyncio
from pyrogram import filters, Client
from pyrogram.types import Message, InlineKeyboardMarkup, InlineKeyboardButton
from pyrogram.enums import ChatMemberStatus
from pyrogram.errors import UserNotParticipant, Forbidden, PeerIdInvalid, ChatAdminRequired, FloodWait
from datetime import datetime, timedelta
from pyrogram import errors
from config import OWNER_ID

# --- BOSS STYLE EMOJIS ---
# 💀💕🥀🌚👀🌙🤍❤‍🩹🩷🩵

async def encode(string):
    string_bytes = string.encode("ascii")
    base64_bytes = base64.urlsafe_b64encode(string_bytes)
    base64_string = (base64_bytes.decode("ascii")).strip("=")
    return base64_string

async def decode(base64_string):
    base64_string = base64_string.strip("=")
    base64_bytes = (base64_string + "=" * (-len(base64_string) % 4)).encode("ascii")
    string_bytes = base64.urlsafe_b64decode(base64_bytes) 
    string = string_bytes.decode("ascii")
    return string

# PERMANENT ADMIN CHECK - UPDATED WITH DB
async def is_admin(client, user_id):
    # Boss ki ID check karo pehle
    if user_id == OWNER_ID:
        return True
        
    # Database se admins ki list fetch karo
    admin_list = await client.mongodb.get_admins_list() 
    
    # Check karo ki user list mein hai ya nahi
    return user_id in admin_list

# --- BOSS ANIMATION FOR AUTO DELETE ---
DEL_MSG = """<b>💀 ᴀᴜᴛᴏ-ᴅᴇʟᴇᴛᴇ ɪɴɪᴛɪᴀᴛᴇᴅ 🥀\n\n🌙 ᴛʜɪs ꜰɪʟᴇ ᴡɪʟʟ ʙᴇ ᴠᴀɴɪsʜᴇᴅ ɪɴ {time}\n\n👀 ꜰᴏʀᴡᴀʀᴅ ɪᴛ ᴛᴏ sᴀᴠᴇᴅ ᴍᴇssᴀɢᴇs ʙᴇꜰᴏʀᴇ ɪᴛ's ɢᴏɴᴇ 🤍</b>"""

async def batch_auto_del_notification(bot_username, messages, delay_time, transfer_link, chat_id, client):
    if not messages: return
    
    # Boss Animation Start
    notification_msg = await client.send_message(
        chat_id=chat_id,
        text=f"💀 **ᴠᴀᴜʟᴛ ᴄʟᴇᴀʀᴀɴᴄᴇ ᴘʀᴏᴄᴇss...** 🌙",
        disable_web_page_preview=True
    )
    await asyncio.sleep(1)
    
    # Convert time helper (agar tumhare code mein ye function pehle se nahi hai, toh ise use kar lena)
    def convert_time(seconds):
        return str(timedelta(seconds=seconds))

    await notification_msg.edit_text(text=DEL_MSG.format(username=bot_username, time=convert_time(delay_time)))
    
    await asyncio.sleep(delay_time)
    
    # Delete Logic
    for msg in messages:
        try: await msg.delete()
        except: pass
    
    if transfer_link:
        name = "💕 ɢᴇᴛ ғɪʟᴇs ᴀɢᴀɪɴ 🩷"
        link = f"https://t.me/{bot_username}?start={transfer_link}"
        button = [[InlineKeyboardButton(text=name, url=link), InlineKeyboardButton(text="💀 ᴄʟᴏsᴇ 🥀", callback_data="close")]]
        await notification_msg.edit_text(text=f"<b>🥀 ᴘʀᴇᴠɪᴏᴜs ᴍᴇssᴀɢᴇs ʜᴀᴠᴇ ʙᴇᴇɴ ᴄʟᴇᴀʀᴇᴅ 💀\n\n🤍 ᴄʟɪᴄᴋ ᴛʜᴇ ʙᴜᴛᴛᴏɴ ʙᴇʟᴏᴡ ᴛᴏ ʀᴇᴛʀɪᴇᴠᴇ ᴛʜᴇᴍ 🩵</b>", reply_markup=InlineKeyboardMarkup(button))
    else:
        await notification_msg.edit_text(f"<b>💀 ᴇᴠᴇʀʏᴛʜɪɴɢ ʜᴀs ʙᴇᴇɴ ᴄʟᴇᴀʀᴇᴅ ꜰʀᴏᴍ ᴛʜᴇ ᴠᴀᴜʟᴛ. 🥀</b>")