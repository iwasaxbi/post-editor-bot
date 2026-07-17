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
    else:
        return 0, 0

#===============================================================#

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

        if not missing_ids:
            return messages

        db_channels = getattr(client, 'db_channels', {})
        for channel_id_str, channel_data in db_channels.items():
            if not channel_data.get('is_active', True):
                continue
            if int(channel_id_str) == primary_db:
                continue
            try:
                additional_msgs = await client.get_messages(chat_id=int(channel_id_str), message_ids=missing_ids)
                valid_additional = [msg for msg in additional_msgs if msg is not None]
                messages.extend(valid_additional)
                found_additional_ids = {msg.id for msg in valid_additional}
                missing_ids = [mid for mid in missing_ids if mid not in found_additional_ids]
                if not missing_ids:
                    break
            except Exception as e:
                client.LOGGER(__name__, client.name).warning(f"Error getting messages from DB channel {channel_id_str}: {e}")
                continue

    except FloodWait as e:
        await asyncio.sleep(e.x)
        return await get_messages_from_db_channels(client, temb_ids)
    except Exception as e:
        client.LOGGER(__name__, client.name).warning(f"Error getting messages from DB channels: {e}")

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
        if seconds == 0 and remainder == 0:
            break
        time_list.append(int(result))
        seconds = int(remainder)
    hmm = len(time_list)
    for x in range(hmm):
        time_list[x] = str(time_list[x]) + time_suffix_list[x]
    if len(time_list) == 4:
        up_time += f"{time_list.pop()}, "
    time_list.reverse()
    up_time += ":".join(time_list)
    return up_time

#===============================================================#

async def is_bot_admin(client, channel_id):
    try:
        bot = await client.get_chat_member(channel_id, "me")
        if bot.status in (ChatMemberStatus.ADMINISTRATOR, ChatMemberStatus.OWNER):
            if bot.privileges:
                required_rights = ["can_invite_users", "can_delete_messages"]
                missing_rights = [right for right in required_rights if not getattr(bot.privileges, right, False)]
                if missing_rights:
                    return False, f"Bot is missing the following rights: {', '.join(missing_rights)}"
            return True, None
        return False, "Bot is not an admin in the channel."
    except errors.ChatAdminRequired:
        return False, "Bot lacks permission to access admin information in this channel."
    except Exception as e:
        return False, f"Unexpected error: {str(e)}"

#===============================================================#
# FIX (instant verification): the per-channel logic that used to run
# sequentially inside a single `for` loop has been pulled out into its own
# coroutine `_check_single_channel`. `check_subscription` now fires all of
# these coroutines together with `asyncio.gather`, so N channels are checked
# in parallel instead of one-by-one. Total wait time now equals the slowest
# single channel check instead of the sum of all of them - this is what
# makes the "I've joined" button feel instant even with multiple fsub
# channels. All the original DB-update / join-request logic per channel is
# unchanged, just moved into its own function.

async def _check_single_channel(client, user_id, channel_id, channel_name, channel_link, request, timer):
    try:
        user = await client.get_chat_member(channel_id, user_id)
        actual_status = user.status

        if actual_status in {ChatMemberStatus.MEMBER, ChatMemberStatus.ADMINISTRATOR, ChatMemberStatus.OWNER}:
            await client.mongodb.update_fsub_status(user_id, channel_id, "joined")
            await client.mongodb.add_channel_user(channel_id, user_id)
            if request and await client.mongodb.has_submitted_join_request(user_id, channel_id):
                await client.mongodb.update_join_request_status(user_id, channel_id, "approved")
            return channel_id, actual_status

        if request:
            has_request = await client.mongodb.has_submitted_join_request(user_id, channel_id)
            if has_request:
                request_status = await client.mongodb.get_join_request_status(user_id, channel_id)
                if request_status == "approved":
                    await client.mongodb.update_fsub_status(user_id, channel_id, "left")
                    await client.mongodb.remove_join_request(user_id, channel_id)
                    return channel_id, ChatMemberStatus.BANNED
                else:
                    await client.mongodb.update_fsub_status(user_id, channel_id, "request_submitted")
                    return channel_id, ChatMemberStatus.MEMBER
            else:
                await client.mongodb.update_fsub_status(user_id, channel_id, "not_requested")
                return channel_id, ChatMemberStatus.BANNED
        else:
            await client.mongodb.update_fsub_status(user_id, channel_id, "left")
            await client.mongodb.remove_channel_user(channel_id, user_id)
            return channel_id, ChatMemberStatus.BANNED

    except UserNotParticipant:
        await client.mongodb.update_fsub_status(user_id, channel_id, "left")
        await client.mongodb.remove_channel_user(channel_id, user_id)
        if request:
            has_request = await client.mongodb.has_submitted_join_request(user_id, channel_id)
            if has_request:
                await client.mongodb.update_fsub_status(user_id, channel_id, "request_submitted")
                return channel_id, ChatMemberStatus.MEMBER
            else:
                await client.mongodb.update_fsub_status(user_id, channel_id, "not_requested")
                return channel_id, ChatMemberStatus.BANNED
        else:
            return channel_id, ChatMemberStatus.BANNED

    except Forbidden:
        client.LOGGER(__name__, client.name).warning(f"Bot lacks permission for {channel_name}.")
        return channel_id, None
    except Exception as e:
        client.LOGGER(__name__, client.name).warning(f"Error checking {channel_name}: {e}")
        return channel_id, None


async def check_subscription(client, user_id):
    if not await client.mongodb.present_user(user_id):
        await client.mongodb.add_user(user_id)

    tasks = [
        _check_single_channel(client, user_id, channel_id, channel_name, channel_link, request, timer)
        for channel_id, (channel_name, channel_link, request, timer) in client.fsub_dict.items()
    ]

    if not tasks:
        return {}

    results = await asyncio.gather(*tasks)
    statuses = {channel_id: status for channel_id, status in results}
    return statuses

#===============================================================#

def is_user_subscribed(statuses):
    return all(
        status in {ChatMemberStatus.MEMBER, ChatMemberStatus.ADMINISTRATOR, ChatMemberStatus.OWNER}
        for status in statuses.values() if status is not None
    ) and bool(statuses)

#===============================================================#
# FIX (no "wait a second..." placeholder): previously a placeholder message
# was always sent immediately and then either deleted (if subscribed) or
# edited into the channels list (if not). That extra send+delete/edit round
# trip added visible lag to every single response, even for users who were
# already subscribed. Now the subscription check (fast, concurrent - see
# above) runs first with no message sent at all. If the user is already
# subscribed, we go straight into `func` with zero extra messages - response
# feels instant. Only if the user is NOT subscribed do we send the channels
# list message (there was nothing to show earlier anyway, since we don't
# know the join status until the check completes).

def force_sub(func):
    async def wrapper(client: Client, message: Message):
        if not client.fsub_dict:
            return await func(client, message)

        user_id = message.from_user.id
        statuses = await check_subscription(client, user_id)

        if is_user_subscribed(statuses):
            return await func(client, message)

        buttons = []
        # FIX (dynamic FSUB text): previously this was a hardcoded string and
        # never read client.messages['FSUB'], so changing the FSUB text via
        # the settings panel had no visible effect for end users. Now it
        # uses the admin-configured FSUB text, falling back to the original
        # default text if nothing has been set yet (so existing bots keep
        # showing the exact same message as before).
        default_channels_message = (
            "<blockquote>✦ ᴡᴀɪᴛ ᴀ ᴍᴏᴍᴇɴᴛ, ᴄᴜᴛɪᴇ~</blockquote>\n\n"
            "ɪ'ᴠᴇ ʙᴇᴇɴ ᴋᴇᴇᴘɪɴɢ ʏᴏᴜʀ ꜰɪʟᴇ sᴀғᴇ ᴀɴᴅ sᴏᴜɴᴅ, ʙᴜᴛ ɪ ᴄᴀɴ'ᴛ ʜᴀɴᴅ ɪᴛ ᴏᴠᴇʀ ᴊᴜsᴛ ʏᴇᴛ\n"
            "▔▔▔▔▔▔▔▔▔▔\n"
            "<blockquote>› ᴊᴏɪɴ ᴛʜᴇ ᴄʜᴀɴɴᴇʟs ʙᴇʟᴏᴡ, ɪᴛ ᴏɴʟʏ ᴛᴀᴋᴇs ᴀ sᴇᴄᴏɴᴅ\n"
            "⌇ ᴛʜᴇɴ ᴄᴏᴍᴇ ʙᴀᴄᴋ ᴀɴᴅ ᴛᴀᴘ ɪ'ᴠᴇ ᴊᴏɪɴᴇᴅ, ɪ'ʟʟ ʙᴇ ᴡᴀɪᴛɪɴɢ ʀɪɢʜᴛ ʜᴇʀᴇ</blockquote>\n"
            "▔▔▔▔▔▔▔▔▔▔\n"
            "≡ ʏᴏᴜʀ ꜰɪʟᴇ ɪs ᴏɴᴇ sᴛᴇᴘ ᴀᴡᴀʏ, ᴘʀᴏᴍɪsᴇ"
        )
        channels_message = client.messages.get('FSUB') or default_channels_message
        # FIX ({first} placeholder not replaced): admin can type {first} in
        # the FSUB text (as seen in the screenshot: "HEY!!, {first} ~YOU
        # NEED TO JOIN...") expecting it to be swapped for the user's name,
        # same as the start text does. It was previously sent as a literal
        # string. Replace it here with the user's actual first name right
        # before sending, so it works no matter what text the admin sets.
        channels_message = channels_message.replace("{first}", message.from_user.first_name or "there")

        channel_count = 0
        for channel_id, (channel_name, channel_link, request, timer) in client.fsub_dict.items():
            status = statuses.get(channel_id, None)

            if timer > 0:
                expire_time = datetime.now() + timedelta(minutes=timer)
                try:
                    invite = await client.create_chat_invite_link(
                        chat_id=channel_id,
                        expire_date=expire_time,
                        creates_join_request=request
                    )
                    channel_link = invite.invite_link
                except Exception as e:
                    client.LOGGER(__name__, client.name).warning(f"Error creating invite link for {channel_name}: {e}")

            if status not in {ChatMemberStatus.MEMBER, ChatMemberStatus.ADMINISTRATOR, ChatMemberStatus.OWNER}:
                if request and await client.mongodb.has_submitted_join_request(user_id, channel_id):
                    request_status = await client.mongodb.get_join_request_status(user_id, channel_id)
                    if request_status == "pending":
                        continue
                channel_count += 1
                buttons.append(InlineKeyboardButton(f"✦ ᴊᴏɪɴ {channel_count}", url=channel_link))

        # Buttons ko 2-2 ki rows mein group karo (fallback 1 per row agar odd count ho)
        rows = [buttons[i:i + 2] for i in range(0, len(buttons), 2)]

        # I've Joined callback button — hamesha akela ek row mein, sabse neeche
        payload = ""
        try:
            from_link = (message.text or "").split(" ")
            if len(from_link) > 1 and from_link[1]:
                payload = from_link[1]
        except Exception:
            pass

        rows.append([InlineKeyboardButton("› ɪ'ᴠᴇ ᴊᴏɪɴᴇᴅ", callback_data=f"fsub_check#{payload}")])

        buttons_markup = InlineKeyboardMarkup(rows) if buttons else None

        photo = client.messages.get('FSUB_PHOTO', '')
        try:
            if photo:
                await message.reply_photo(caption=channels_message, photo=photo, reply_markup=buttons_markup)
            else:
                await message.reply(channels_message, reply_markup=buttons_markup)
        except Exception as e:
            client.LOGGER(__name__, client.name).warning(f"Error sending force sub message: {e}")

    return wrapper

#===============================================================#

@Client.on_callback_query(filters.regex(r"^fsub_check#"))
async def handle_fsub_check(client: Client, query):
    user_id = query.from_user.id
    data = query.data.split("#")
    payload = data[1] if len(data) > 1 else ""

    statuses = await check_subscription(client, user_id)

    if is_user_subscribed(statuses):
        try:
            await query.message.delete()
        except Exception:
            pass
        # FIX v2 (permanent - pehla attempt fail ho gaya tha):
        # Pehle humne "/start" bhejke turant .delete() kiya tha, lekin wo
        # RACE CONDITION tha - hum message delete kar rahe the isse pehle
        # ki Telegram ka naya-message update Pyrogram ke dispatcher tak
        # pahunch ke start_command() ko trigger kare. Result: message
        # delete ho gaya lekin home page kabhi bana hi nahi.
        #
        # Ab hum start_command() ko DIRECTLY yahin se call karte hain aur
        # `await` karte hain - matlab Telegram ke dispatcher ka wait hi
        # nahi karna, hum khud seedha function chala rahe hain aur uske
        # poora hone (home page bhej dene) tak rukte hain. Uske BAAD hi
        # trigger message delete karte hain - ab koi race nahi bachta.
        #
        # start_command import yahan (function ke andar) kiya hai taaki
        # circular import na ho (plugins/start.py already
        # helper/helper_func.py se import karta hai upar).
        try:
            if payload and payload != "check":
                trigger_msg = await client.send_message(user_id, f"/start {payload}")
            else:
                trigger_msg = await client.send_message(user_id, "/start")

            # ROOT CAUSE FIX: client.send_message() bot ki taraf se message
            # bhejta hai, isliye trigger_msg.from_user = BOT hota hai, us
            # asli USER ka nahi jisne "I've joined" click kiya tha!
            # start_command() ke andar bahut jagah message.from_user.id,
            # .username, .first_name use hota hai (aur force_sub decorator
            # mein bhi) - bot ka from_user use hone se ya to galat user pe
            # kaam ho raha tha ya kisi field ke missing/None hone se crash
            # ho raha tha ('NoneType' object has no attribute 'id').
            #
            # Fix: query.from_user (jo asli user hai jisne button dabaya)
            # ko trigger_msg.from_user pe copy kar do, taaki start_command
            # ko bilkul waisa hi message mile jaisा real /start command se
            # milta - sahi user_id, sahi username, sahi first_name, sab.
            try:
                trigger_msg.from_user = query.from_user
            except Exception as e:
                client.LOGGER(__name__, client.name).warning(f"Could not overwrite from_user on trigger_msg: {e}")

            try:
                from plugins.start import start_command
                # start_command @force_sub se wrapped hai - user ab subscribed
                # hai (upar hi check ho chuka hai), toh force_sub turant
                # asli function tak pahunch jayega, koi extra fsub msg nahi aayega.
                await start_command(client, trigger_msg)
            except Exception as e:
                client.LOGGER(__name__, client.name).warning(f"Error directly calling start_command after fsub check: {e}")

            # Ab jaake delete karo - start_command poora chal chuka hai
            # (home page bhej diya gaya hai), isliye ab "/start" text
            # delete karna safe hai, koi race nahi.
            try:
                await trigger_msg.delete()
            except Exception:
                pass
        except Exception as e:
            client.LOGGER(__name__, client.name).warning(f"Error auto-starting after fsub check: {e}")
    else:
      await query.answer(
            "✦ ᴏᴏᴘs, ɴᴏᴛ ʏᴇᴛ ~ ᴊᴏɪɴ ᴀʟʟ ᴄʜᴀɴɴᴇʟs ꜰɪʀsᴛ ✧",
            show_alert=True
        )

#===============================================================#

def convert_time(duration_seconds: int) -> str:
    periods = [
        ('Yᴇᴀʀ', 60 * 60 * 24 * 365),
        ('Mᴏɴᴛʜ', 60 * 60 * 24 * 30),
        ('Day', 60 * 60 * 24),
        ('Hour', 60 * 60),
        ('Minute', 60),
        ('Second', 1)
    ]
    parts = []
    for period_name, period_seconds in periods:
        if duration_seconds >= period_seconds:
            num_periods = duration_seconds // period_seconds
            duration_seconds %= period_seconds
            parts.append(f"{num_periods} {period_name}{'s' if num_periods > 1 else ''}")
    if len(parts) == 0:
        return "0 Sᴇᴄᴏɴᴅ"
    elif len(parts) == 1:
        return parts[0]
    else:
        return ', '.join(parts[:-1]) + ' ᴀɴᴅ ' + parts[-1]

#===============================================================#

DEL_MSG = """<b>This File is deleting automatically in <a href="https://t.me/{username}">{time}</a>.. Forward in your Saved Messages..!</b>"""

async def auto_del_notification(bot_username, msg, delay_time, transfer):
    temp = await msg.reply_text(DEL_MSG.format(username=bot_username, time=convert_time(delay_time)), disable_web_page_preview=True)
    await asyncio.sleep(delay_time)
    try:
        if transfer_link:
            button = [[
                InlineKeyboardButton(text="✦ ɢᴇᴛ ꜰɪʟᴇs", callback_data=f"getfiles#{transfer_link}"),
                InlineKeyboardButton(text="ᴄʟᴏsᴇ", callback_data="close")
            ]]
            if delivery_photo:
                await notification_msg.edit_caption(caption=deleted_text, reply_markup=InlineKeyboardMarkup(button))
            else:
                await notification_msg.edit_text(text=deleted_text, reply_markup=InlineKeyboardMarkup(button), disable_web_page_preview=True)
        else:
            if delivery_photo:
                await notification_msg.edit_caption(caption=deleted_text)
            else:
                await notification_msg.edit_text(text=deleted_text, disable_web_page_preview=True)
    except Exception as e:
        print(f"Error updating notification message: {e}")

#===============================================================#

async def delete_message(msg, delay_time):
    await asyncio.sleep(delay_time)
    try:
        await msg.delete()
    except Exception as e:
        print(f"Error occurred on delete_message(): {e}")

#===============================================================#

async def batch_auto_del_notification(bot_username, messages, delay_time, transfer_link, chat_id, client):
    if not messages:
        return

    delivery_photo = None
    try:
        import random
        pool = await client.mongodb.get_random_photos("DELIVERY")
        if pool:
            delivery_photo = random.choice(pool)
    except Exception as e:
        print(f"DELIVERY pool fetch failed: {e}")

    del_text = (
        f"<blockquote>✦ ꜰɪʟᴇs ᴅᴇʟɪᴠᴇʀᴇᴅ</blockquote>\n"
        f"›› ᴀᴜᴛᴏ ᴅᴇʟᴇᴛᴇ ɪɴ: <a href='https://t.me/{bot_username}'>{convert_time(delay_time)}</a>\n"
        f"›› ꜰᴏʀᴡᴀʀᴅ ᴛᴏ sᴀᴠᴇᴅ ᴍᴇssᴀɢᴇs ᴛᴏ ᴋᴇᴇᴘ ᴛʜᴇᴍ."
    )

    try:
        if delivery_photo:
            notification_msg = await client.send_photo(chat_id=chat_id, photo=delivery_photo, caption=del_text)
        else:
            notification_msg = await client.send_message(chat_id=chat_id, text=del_text, disable_web_page_preview=True)
    except Exception as e:
        print(f"Error sending delivery notification: {e}")
        return

    await asyncio.sleep(delay_time)

    for msg in messages:
        try:
            await msg.delete()
        except Exception as e:
            print(f"Error deleting message {getattr(msg, 'id', 'Unknown')}: {e}")

    deleted_text = (
        f"<blockquote>✦ ꜰɪʟᴇs ᴅᴇʟᴇᴛᴇᴅ</blockquote>\n"
        f"›› ꜰɪʟᴇs ʜᴀᴠᴇ ʙᴇᴇɴ ᴀᴜᴛᴏ ᴅᴇʟᴇᴛᴇᴅ."
    )

    try:
        if transfer_link:
            name = "✦ ɢᴇᴛ ꜰɪʟᴇs"
            link = f"https://t.me/{bot_username}?start={transfer_link}"
            button = [[
                InlineKeyboardButton(text=name, url=link),
                InlineKeyboardButton(text="ᴄʟᴏsᴇ", callback_data="close")
            ]]
            if delivery_photo:
                await notification_msg.edit_caption(caption=deleted_text, reply_markup=InlineKeyboardMarkup(button))
            else:
                await notification_msg.edit_text(text=deleted_text, reply_markup=InlineKeyboardMarkup(button), disable_web_page_preview=True)
        else:
            if delivery_photo:
                await notification_msg.edit_caption(caption=deleted_text)
            else:
                await notification_msg.edit_text(text=deleted_text, disable_web_page_preview=True)
    except Exception as e:
        print(f"Error updating notification message: {e}")

#===============================================================#

async def handle_get_files_unlock(client: Client, query):
    user_id = query.from_user.id
    data = query.data.split("#", 1)
    transfer_link = data[1] if len(data) > 1 else ""

    is_pro = await client.mongodb.is_pro(user_id)
    is_admin = user_id in client.admins

    if is_pro or is_admin:
        await query.answer()
        await client.send_message(user_id, f"/start {transfer_link}")
        return

    credit_used = await client.mongodb.use_refer_credit(user_id)
    if credit_used:
        await query.answer("✦ Unlocked!", show_alert=False)
        await client.send_message(user_id, f"/start {transfer_link}")
        return

    await query.answer(
        "⚡ Skip the hassle — Buy Premium for instant access, no referrals needed.",
        show_alert=True
    )

    ref_link = f"https://t.me/{client.username}?start=ref_{user_id}"
    text = (
        f"<blockquote>✦ ꜰɪʟᴇs ʟᴏᴄᴋᴇᴅ</blockquote>\n"
        f"›› ʀᴇꜰᴇʀ 1 ꜰʀɪᴇɴᴅ ᴛᴏ ᴜɴʟᴏᴄᴋ ᴛʜᴇsᴇ ꜰɪʟᴇs ᴀɢᴀɪɴ, ꜰʀᴇᴇ."
    )
    buttons = [
        [InlineKeyboardButton(text="✦ Refer & Unlock", url=ref_link)],
        [InlineKeyboardButton(text="🏠 Home", callback_data="home"), InlineKeyboardButton(text="« Back", callback_data="close")]
    ]

    try:
        locked_photo = None
        import random
        pool = await client.mongodb.get_random_photos("LOCKED")
        if pool:
            locked_photo = random.choice(pool)

        if locked_photo:
            await client.send_photo(chat_id=user_id, photo=locked_photo, caption=text, reply_markup=InlineKeyboardMarkup(buttons))
        else:
            await client.send_message(chat_id=user_id, text=text, reply_markup=InlineKeyboardMarkup(buttons), disable_web_page_preview=True)
    except Exception as e:
        client.LOGGER(__name__, client.name).warning(f"Error sending lock message: {e}")