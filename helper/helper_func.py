import base64
import re
import asyncio
from pyrogram import filters, Client
from pyrogram.types import Message, InlineKeyboardMarkup, InlineKeyboardButton
from pyrogram.enums import ChatMemberStatus
from pyrogram.errors import UserNotParticipant, Forbidden, PeerIdInvalid, ChatAdminRequired, FloodWait
from datetime import datetime, timedelta
from pyrogram import errors

#===============================================================#

async def encode(string):
    string_bytes = string.encode("ascii")
    base64_bytes = base64.urlsafe_b64encode(string_bytes)
    base64_string = (base64_bytes.decode("ascii")).strip("=")
    return base64_string

#===============================================================#

async def decode(base64_string):
    base64_string = base64_string.strip("=") 
    base64_bytes = (base64_string + "=" * (-len(base64_string) % 4)).encode("ascii")
    string_bytes = base64.urlsafe_b64decode(base64_bytes) 
    string = string_bytes.decode("ascii")
    return string

#===============================================================#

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

#===============================================================#

async def get_message_id(client, message):
    if message.forward_from_chat:
        if message.forward_from_chat.id == client.db:
            return message.forward_from_message_id, client.db
        db_channels = getattr(client, 'db_channels', {})
        for channel_id_str in db_channels.keys():
            if message.forward_from_chat.id == int(channel_id_str):
                return message.forward_from_message_id, int(channel_id_str)
        return 0, 0
    elif message.forward_sender_name:
        return 0, 0
    elif message.text:
        pattern = r"https://t.me/(?:c/)?(.*)/(\d+)"
        matches = re.match(pattern, message.text)
        if not matches:
            return 0, 0
        channel_id = matches.group(1)
        msg_id = int(matches.group(2))
        if channel_id.isdigit():
            if f"-100{channel_id}" == str(client.db):
                return msg_id, client.db
            db_channels = getattr(client, 'db_channels', {})
            for channel_id_str in db_channels.keys():
                if f"-100{channel_id}" == channel_id_str:
                    return msg_id, int(channel_id_str)
        else:
            if hasattr(client, 'db_channel') and channel_id == client.db_channel.username:
                return msg_id, client.db
            db_channels = getattr(client, 'db_channels', {})
            for channel_id_str, channel_data in db_channels.items():
                try:
                    chat = await client.get_chat(int(channel_id_str))
                    if hasattr(chat, 'username') and chat.username == channel_id:
                        return msg_id, int(channel_id_str)
                except:
                    continue
    return 0, 0

async def get_message_id_legacy(client, message):
    msg_id, _ = await get_message_id(client, message)
    return msg_id

#===============================================================#

async def get_messages_from_db_channels(client, temb_ids):
    messages = []
    try:
        primary_db = getattr(client, 'primary_db_channel', client.db)
        msgs = await client.get_messages(chat_id=primary_db, message_ids=temb_ids)
        valid_msgs = [msg for msg in msgs if msg is not None]
        messages.extend(valid_msgs)
        found_ids = {msg.id for msg in valid_msgs}
        missing_ids = [mid for mid in temb_ids if mid not in found_ids]
        if not missing_ids: return messages
        
        db_channels = getattr(client, 'db_channels', {})
        for channel_id_str, channel_data in db_channels.items():
            if not channel_data.get('is_active', True) or int(channel_id_str) == primary_db: continue
            try:
                additional_msgs = await client.get_messages(chat_id=int(channel_id_str), message_ids=missing_ids)
                valid_additional = [msg for msg in additional_msgs if msg is not None]
                messages.extend(valid_additional)
                found_additional_ids = {msg.id for msg in valid_additional}
                missing_ids = [mid for mid in missing_ids if mid not in found_additional_ids]
                if not missing_ids: break
            except Exception as e:
                client.LOGGER(__name__, client.name).warning(f"Error: {e}")
                continue
    except FloodWait as e:
        await asyncio.sleep(e.x)
        return await get_messages_from_db_channels(client, temb_ids)
    except Exception as e:
        client.LOGGER(__name__, client.name).warning(f"Error: {e}")
    return messages

#===============================================================#

def get_readable_time(seconds: int) -> str:
    count = 0
    up_time = ""
    time_list = []
    time_suffix_list = ["s", "m", "h", "days"]
    while count < 4:
        count += 1
        remainder, result = divmod(seconds, 60) if count < 3 else divmod(seconds, 24)
        if seconds == 0 and remainder == 0: break
        time_list.append(int(result))
        seconds = int(remainder)
    hmm = len(time_list)
    for x in range(hmm): time_list[x] = str(time_list[x]) + time_suffix_list[x]
    if len(time_list) == 4: up_time += f"{time_list.pop()}, "
    time_list.reverse()
    up_time += ":".join(time_list)
    return up_time

#===============================================================#

def force_sub(func):
    async def wrapper(client: Client, message: Message):
        if not client.fsub_dict: return await func(client, message)
        
        photo = client.messages.get('FSUB_PHOTO', '')
        if photo:
            msg = await message.reply_photo(caption="<b>ᴡᴀɪᴛ ᴀ sᴇᴄᴏɴᴅ.....</b>", photo=photo)
        else:
            msg = await message.reply("<code><b>ᴡᴀɪᴛ ᴀ sᴇᴄᴏɴᴅ.....</b></code>")
            
        user_id = message.from_user.id
        statuses = await check_subscription(client, user_id)
        if is_user_subscribed(statuses):
            await msg.delete()
            return await func(client, message)

        buttons = []
        channels_message = f"{client.messages.get('FSUB', '')}\n\n"
        for channel_id, (name, link, req, timer) in client.fsub_dict.items():
            buttons.append([InlineKeyboardButton(name, url=link)])

        # ✅ Always visible Try Again button logic
        from_link = message.text.split(" ")
        code = from_link[1] if len(from_link) > 1 else ""
        try_again_link = f"https://t.me/{client.username}/?start={code}"
        buttons.append([InlineKeyboardButton("🔄 Try Again", url=try_again_link)])

        buttons_markup = InlineKeyboardMarkup(buttons)
        try: await msg.edit_text(text=channels_message, reply_markup=buttons_markup)
        except: await msg.delete(); await message.reply(text=channels_message, reply_markup=buttons_markup)
    return wrapper

#===============================================================#
# Auto Delete & Other Functions (Keep original logic)
#===============================================================#

def convert_time(duration_seconds: int) -> str:
    periods = [('Yᴇᴀʀ', 60*60*24*365), ('Mᴏɴᴛʜ', 60*60*24*30), ('Day', 60*60*24), ('Hour', 60*60), ('Minute', 60), ('Second', 1)]
    parts = []
    for p_name, p_sec in periods:
        if duration_seconds >= p_sec:
            n = duration_seconds // p_sec
            duration_seconds %= p_sec
            parts.append(f"{n} {p_name}{'s' if n > 1 else ''}")
    return parts[0] if len(parts) == 1 else ', '.join(parts[:-1]) + ' ᴀɴᴅ ' + parts[-1] if parts else "0 Sᴇᴄᴏɴᴅ"

async def auto_del_notification(bot_username, msg, delay_time, transfer):
    temp = await msg.reply_text("<b>Deleting soon...</b>")
    await asyncio.sleep(delay_time)
    await temp.delete()
    try: await msg.delete()
    except: pass