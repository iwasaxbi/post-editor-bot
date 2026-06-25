import base64
import re
import asyncio
from pyrogram import filters, Client
from pyrogram.types import Message, InlineKeyboardMarkup, InlineKeyboardButton
from pyrogram.enums import ChatMemberStatus
from pyrogram.errors import UserNotParticipant, Forbidden, PeerIdInvalid, ChatAdminRequired, FloodWait
from datetime import datetime, timedelta
from pyrogram import errors

# --- Helper Functions ---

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

async def get_messages(client, message_ids):
    messages = []
    total_messages = 0
    while total_messages != len(message_ids):
        temb_ids = message_ids[total_messages:total_messages+200]
        try:
            msgs = await get_messages_from_db_channels(client, temb_ids)
        except FloodWait as e:
            await asyncio.sleep(e.x)
            msgs = await get_messages_from_db_channels(client, temb_ids)
        except:
            pass
        total_messages += len(temb_ids)
        messages.extend(msgs)
    return messages

async def get_message_id(client, message):
    if message.forward_from_chat:
        if message.forward_from_chat.id == client.db:
            return message.forward_from_message_id, client.db
        db_channels = getattr(client, 'db_channels', {})
        for channel_id_str in db_channels.keys():
            if message.forward_from_chat.id == int(channel_id_str):
                return message.forward_from_message_id, int(channel_id_str)
        return 0, 0
    elif message.text:
        pattern = r"https://t.me/(?:c/)?(.*)/(\d+)"
        matches = re.match(pattern, message.text)
        if not matches: return 0, 0
        channel_id, msg_id = matches.group(1), int(matches.group(2))
        if channel_id.isdigit():
            if f"-100{channel_id}" == str(client.db): return msg_id, client.db
        return 0, 0
    return 0, 0

async def get_messages_from_db_channels(client, temb_ids):
    try:
        primary_db = getattr(client, 'primary_db_channel', client.db)
        msgs = await client.get_messages(chat_id=primary_db, message_ids=temb_ids)
        return [msg for msg in msgs if msg is not None]
    except FloodWait as e:
        await asyncio.sleep(e.x)
        return await get_messages_from_db_channels(client, temb_ids)
    except: return []

async def is_bot_admin(client, channel_id):
    try:
        bot = await client.get_chat_member(channel_id, "me")
        if bot.status in (ChatMemberStatus.ADMINISTRATOR, ChatMemberStatus.OWNER):
            return True, None
        return False, "Bot is not an admin."
    except Exception as e:
        return False, str(e)

def force_sub(func):
    async def wrapper(client, message):
        if not client.fsub_dict: return await func(client, message)
        
        user_id = message.from_user.id
        statuses = await check_subscription(client, user_id)
        
        if is_user_subscribed(statuses):
            return await func(client, message)

        buttons = []
        for channel_id, (name, link, req, timer) in client.fsub_dict.items():
            buttons.append([InlineKeyboardButton(name, url=link)])
        
        # TRY AGAIN LOGIC
        from_link = message.text.split(" ")
        code = from_link[1] if len(from_link) > 1 else ""
        try_again_link = f"https://t.me/{client.username}/?start={code}"
        buttons.append([InlineKeyboardButton("🔄 Try Again", url=try_again_link)])

        await message.reply("<b>‼️ You haven't subscribed yet!</b>", reply_markup=InlineKeyboardMarkup(buttons))
    return wrapper

def is_user_subscribed(statuses):
    return all(s in {ChatMemberStatus.MEMBER, ChatMemberStatus.ADMINISTRATOR, ChatMemberStatus.OWNER} for s in statuses.values()) if statuses else True

async def check_subscription(client, user_id):
    statuses = {}
    for channel_id, (name, link, req, timer) in client.fsub_dict.items():
        try:
            user = await client.get_chat_member(channel_id, user_id)
            statuses[channel_id] = user.status
        except: statuses[channel_id] = ChatMemberStatus.BANNED
    return statuses

async def auto_del_notification(bot_username, msg, delay_time, transfer):
    temp = await msg.reply_text("<b>Deleting soon...</b>")
    await asyncio.sleep(delay_time)
    await temp.delete()
    try: await msg.delete()
    except: pass