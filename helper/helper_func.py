import base64
import re
import asyncio
from pyrogram import filters, Client
from pyrogram.types import Message, Chat, InlineKeyboardMarkup, InlineKeyboardButton
from pyrogram.enums import ChatMemberStatus, ChatType
from pyrogram.errors import UserNotParticipant, Forbidden, PeerIdInvalid, ChatAdminRequired, FloodWait
from datetime import datetime, timedelta
from pyrogram import errors
from helper.bot_api import api_btn, send_styled_photo, send_styled_message, edit_styled_media, edit_styled_text, edit_styled_caption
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

async def _bg_update_joined(client, user_id, channel_id, request):
    try:
        await client.mongodb.update_fsub_status(user_id, channel_id, "joined")
        await client.mongodb.add_channel_user(channel_id, user_id)
        if request and await client.mongodb.has_submitted_join_request(user_id, channel_id):
            await client.mongodb.update_join_request_status(user_id, channel_id, "approved")
    except Exception:
        pass


async def _check_single_channel(client, user_id, channel_id, channel_name, channel_link, request, timer):
    try:
        user = await client.get_chat_member(channel_id, user_id)
        actual_status = user.status

        if actual_status in {ChatMemberStatus.MEMBER, ChatMemberStatus.ADMINISTRATOR, ChatMemberStatus.OWNER}:
            asyncio.create_task(_bg_update_joined(client, user_id, channel_id, request))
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
                    asyncio.create_task(client.mongodb.update_fsub_status(user_id, channel_id, "request_submitted"))
                    return channel_id, ChatMemberStatus.MEMBER
            else:
                asyncio.create_task(client.mongodb.update_fsub_status(user_id, channel_id, "not_requested"))
                return channel_id, ChatMemberStatus.BANNED
        else:
            asyncio.create_task(client.mongodb.update_fsub_status(user_id, channel_id, "left"))
            asyncio.create_task(client.mongodb.remove_channel_user(channel_id, user_id))
            return channel_id, ChatMemberStatus.BANNED

    except UserNotParticipant:
        asyncio.create_task(client.mongodb.update_fsub_status(user_id, channel_id, "left"))
        asyncio.create_task(client.mongodb.remove_channel_user(channel_id, user_id))
        if request:
            has_request = await client.mongodb.has_submitted_join_request(user_id, channel_id)
            if has_request:
                asyncio.create_task(client.mongodb.update_fsub_status(user_id, channel_id, "request_submitted"))
                return channel_id, ChatMemberStatus.MEMBER
            else:
                asyncio.create_task(client.mongodb.update_fsub_status(user_id, channel_id, "not_requested"))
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
    tasks = [
        _check_single_channel(client, user_id, channel_id, channel_name, channel_link, request, timer)
        for channel_id, (channel_name, channel_link, request, timer) in client.fsub_dict.items()
    ]

    if not tasks:
        return {}

    results = await asyncio.gather(*tasks)
    return {channel_id: status for channel_id, status in results}

#===============================================================#

def is_user_subscribed(statuses):
    return all(
        status in {ChatMemberStatus.MEMBER, ChatMemberStatus.ADMINISTRATOR, ChatMemberStatus.OWNER}
        for status in statuses.values() if status is not None
    ) and bool(statuses)

#===============================================================#

_LAST_MENU_MSG = {}

async def delete_last_menu(client: Client, user_id: int):
    """Delete the previously tracked top-level bot menu/prompt message for this user, if any."""
    prev = _LAST_MENU_MSG.pop(user_id, None)
    if prev:
        try:
            await client.delete_messages(chat_id=user_id, message_ids=prev)
        except Exception:
            pass

def track_menu(user_id: int, message_id):
    if message_id:
        _LAST_MENU_MSG[user_id] = message_id

#===============================================================#

async def _safe_delete_msg(client: Client, chat_id: int, msg_id: int):
    try:
        await client.delete_messages(chat_id=chat_id, message_ids=msg_id)
    except Exception:
        pass


async def send_or_edit_menu(client: Client, chat_id: int, user_id: int, photo: str, caption: str,
                             api_keyboard: list, fallback_keyboard: list, message_effect_id=None,
                             force_new: bool = False):
    """Edit the previously tracked menu message in place when possible.
    If force_new=True, sends a fresh menu immediately and deletes the old one in the background."""
    prev_id = _LAST_MENU_MSG.get(user_id)

    if prev_id and not force_new:
        try:
            if photo:
                ok = await edit_styled_media(chat_id, prev_id, photo, caption, api_keyboard)
                if not ok:
                    from pyrogram.types import InputMediaPhoto
                    await client.edit_message_media(
                        chat_id, prev_id,
                        InputMediaPhoto(photo, caption=caption, parse_mode="html"),
                        reply_markup=InlineKeyboardMarkup(fallback_keyboard)
                    )
            else:
                ok = await edit_styled_text(chat_id, prev_id, caption, api_keyboard)
                if not ok:
                    await client.edit_message_text(
                        chat_id, prev_id, caption,
                        reply_markup=InlineKeyboardMarkup(fallback_keyboard),
                        disable_web_page_preview=True
                    )
            track_menu(user_id, prev_id)
            return
        except Exception:
            pass

    old_id = _LAST_MENU_MSG.pop(user_id, None) if force_new else None

    if photo:
        sent = await send_styled_photo(chat_id, photo, caption, api_keyboard, message_effect_id)
        if sent:
            track_menu(user_id, sent.get("result", {}).get("message_id"))
        else:
            sent_msg = await client.send_photo(
                chat_id=chat_id, photo=photo, caption=caption,
                message_effect_id=message_effect_id, reply_markup=InlineKeyboardMarkup(fallback_keyboard)
            )
            track_menu(user_id, sent_msg.id)
    else:
        sent = await send_styled_message(chat_id, caption, api_keyboard, message_effect_id)
        if sent:
            track_menu(user_id, sent.get("result", {}).get("message_id"))
        else:
            sent_msg = await client.send_message(
                chat_id=chat_id, text=caption,
                message_effect_id=message_effect_id, reply_markup=InlineKeyboardMarkup(fallback_keyboard)
            )
            track_menu(user_id, sent_msg.id)

    if old_id:
        asyncio.create_task(_safe_delete_msg(client, chat_id, old_id))

#===============================================================#

async def clear_pending_listener(client: Client, user_id: int):
    """Cancel any dangling client.ask()/client.listen() for this user (e.g. from /genlink or /batch)
    so it can't swallow their next message — including /start — and hang indefinitely."""
    try:
        await client.stop_listening(user_id=user_id)
    except Exception:
        pass

#===============================================================#

def force_sub(func):
    async def wrapper(client: Client, message: Message):
        if not client.fsub_dict:
            return await func(client, message)

        user_id = message.from_user.id
        statuses = await check_subscription(client, user_id)

        if is_user_subscribed(statuses):
            return await func(client, message)

        api_buttons = []
        fallback_buttons = []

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
        channels_message = channels_message.replace("{first}", message.from_user.first_name or "there")

        payload = ""
        try:
            from_link = (message.text or "").split(" ")
            if len(from_link) > 1 and from_link[1]:
                payload = from_link[1]
        except Exception:
            pass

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
                api_buttons.append(api_btn(f"✦ ᴊᴏɪɴ {channel_count}", url=channel_link))
                fallback_buttons.append(InlineKeyboardButton(f"✦ ᴊᴏɪɴ {channel_count}", url=channel_link))

        api_rows = [api_buttons[i:i + 2] for i in range(0, len(api_buttons), 2)]
        fallback_rows = [fallback_buttons[i:i + 2] for i in range(0, len(fallback_buttons), 2)]

        api_rows.append([api_btn("↻ ɪ'ᴠᴇ ᴊᴏɪɴᴇᴅ", callback_data=f"fsub_check#{payload}", style="primary")])
        fallback_rows.append([InlineKeyboardButton("↻ ɪ'ᴠᴇ ᴊᴏɪɴᴇᴅ", callback_data=f"fsub_check#{payload}")])

        buttons_markup = InlineKeyboardMarkup(fallback_rows) if fallback_buttons else None

        await delete_last_menu(client, user_id)

        photo = client.messages.get('FSUB_PHOTO', '')
        try:
            if photo:
                sent = False
                if api_buttons:
                    sent = await send_styled_photo(
                        chat_id=message.chat.id,
                        photo=photo,
                        caption=channels_message,
                        keyboard=api_rows
                    )
                if sent:
                    track_menu(user_id, sent.get("result", {}).get("message_id"))
                else:
                    sent_msg = await message.reply_photo(caption=channels_message, photo=photo, reply_markup=buttons_markup)
                    track_menu(user_id, sent_msg.id)
            else:
                sent = False
                if api_buttons:
                    sent = await send_styled_message(
                        chat_id=message.chat.id,
                        text=channels_message,
                        keyboard=api_rows
                    )
                if sent:
                    track_menu(user_id, sent.get("result", {}).get("message_id"))
                else:
                    sent_msg = await message.reply(channels_message, reply_markup=buttons_markup)
                    track_menu(user_id, sent_msg.id)
        except Exception as e:
            client.LOGGER(__name__, client.name).warning(f"Error sending force sub message: {e}")

        message.stop_propagation()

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
        try:
            if payload and payload != "check":
                trigger_msg = await client.send_message(user_id, f"/start {payload}")
            else:
                trigger_msg = await client.send_message(user_id, "/start")

            try:
                trigger_msg.from_user = query.from_user
            except Exception as e:
                client.LOGGER(__name__, client.name).warning(f"Could not overwrite from_user on trigger_msg: {e}")

            try:
                from plugins.start import start_command
                await start_command(client, trigger_msg)
            except Exception as e:
                client.LOGGER(__name__, client.name).warning(f"Error directly calling start_command after fsub check: {e}")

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
        f"▔▔▔▔▔▔▔▔▔▔\n"
        f"›› <b>ᴀᴜᴛᴏ ᴅᴇʟᴇᴛᴇ ɪɴ:</b> <a href='https://t.me/{bot_username}'>{convert_time(delay_time)}</a>\n"
        f"›› <i>ꜰᴏʀᴡᴀʀᴅ ᴛᴏ sᴀᴠᴇᴅ ᴍᴇssᴀɢᴇs ᴛᴏ ᴋᴇᴇᴘ ᴛʜᴇᴍ sᴀꜰᴇ</i>"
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
        f"<blockquote>↻ ꜰɪʟᴇs ᴇxᴘɪʀᴇᴅ</blockquote>\n"
        f"▔▔▔▔▔▔▔▔▔▔\n"
        f"›› <i>ᴘʀᴇᴠɪᴏᴜs ꜰɪʟᴇs ᴡᴇʀᴇ ᴀᴜᴛᴏ-ᴅᴇʟᴇᴛᴇᴅ.</i>\n"
        f"›› <i>ᴛᴀᴘ <b>ɢᴇᴛ ꜰɪʟᴇs</b> ʙᴇʟᴏᴡ ᴛᴏ ꜰᴇᴛᴄʜ ᴛʜᴇᴍ ᴀɢᴀɪɴ.</i>"
    )

    try:
        if transfer_link:
            cb_data = f"getfiles#{transfer_link}"
            use_cb = len(cb_data.encode()) <= 64

            api_rows = [
                [api_btn("◈ ɢᴇᴛ ꜰɪʟᴇs", callback_data=cb_data, style="primary") if use_cb else api_btn("◈ ɢᴇᴛ ꜰɪʟᴇs", url=f"https://t.me/{bot_username}?start={transfer_link}", style="primary")],
                [api_btn("✕ ᴄʟᴏsᴇ", callback_data="close", style="danger")]
            ]
            fallback_rows = [
                [InlineKeyboardButton("◈ ɢᴇᴛ ꜰɪʟᴇs", callback_data=cb_data) if use_cb else InlineKeyboardButton("◈ ɢᴇᴛ ꜰɪʟᴇs", url=f"https://t.me/{bot_username}?start={transfer_link}")],
                [InlineKeyboardButton("✕ ᴄʟᴏsᴇ", callback_data="close")]
            ]

            if delivery_photo:
                ok = await edit_styled_caption(chat_id, notification_msg.id, deleted_text, api_rows)
                if not ok:
                    await notification_msg.edit_caption(caption=deleted_text, reply_markup=InlineKeyboardMarkup(fallback_rows))
            else:
                ok = await edit_styled_text(chat_id, notification_msg.id, deleted_text, api_rows)
                if not ok:
                    await notification_msg.edit_text(text=deleted_text, reply_markup=InlineKeyboardMarkup(fallback_rows), disable_web_page_preview=True)
        else:
            if delivery_photo:
                await notification_msg.edit_caption(caption=deleted_text)
            else:
                await notification_msg.edit_text(text=deleted_text, disable_web_page_preview=True)
    except Exception as e:
        print(f"Error updating notification message: {e}")
#===============================================================#

async def _deliver_via_start(client: Client, user_id: int, transfer_link: str, from_user):
    """Invoke start_command's deep-link delivery logic directly — no visible /start message is sent."""
    fake_msg = Message(
        client=client,
        id=0,
        chat=Chat(client=client, id=user_id, type=ChatType.PRIVATE),
        from_user=from_user,
        date=datetime.now(),
        text=f"/start {transfer_link}"
    )
    try:
        from plugins.start import start_command
        await start_command(client, fake_msg)
    except Exception as e:
        client.LOGGER(__name__, client.name).warning(f"Error directly calling start_command for get-files unlock: {e}")

#===============================================================#

async def handle_get_files_unlock(client: Client, query):
    user_id = query.from_user.id
    data = query.data.split("#", 1)
    transfer_link = data[1] if len(data) > 1 else ""

    await query.answer()
    await _deliver_via_start(client, user_id, transfer_link, query.from_user)
