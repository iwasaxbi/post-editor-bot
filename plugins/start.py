from helper.helper_func import *
from pyrogram import Client, filters
from pyrogram.types import Message, InlineKeyboardMarkup, InlineKeyboardButton
import humanize
import random
from plugins.premium_hooks import check_and_track_usage, show_wait_timer, send_limit_nudge
from config import MSG_EFFECT, OWNER_ID
from plugins.shortner import get_short
from helper.helper_func import get_messages, force_sub, decode, batch_auto_del_notification
import asyncio

#===============================================================#

async def _pick_random_photo(client, photo_type: str, fallback_key: str) -> str:
    try:
        pool = await client.mongodb.get_random_photos(photo_type)
        if pool:
            if len(pool) > 1:
                last = await client.mongodb.get_last_shown_photo(photo_type)
                choices = [p for p in pool if p != last] or pool
            else:
                choices = pool
            chosen = random.choice(choices)
            await client.mongodb.set_last_shown_photo(photo_type, chosen)
            return chosen
    except Exception as e:
        client.LOGGER(__name__, client.name).warning(
            f"Random photo pool fetch failed for {photo_type}: {e}"
        )
    return await client.mongodb.get_message_setting(fallback_key, default="")

#===============================================================#

@Client.on_message(filters.command('start') & filters.private)
@force_sub
async def start_command(client: Client, message: Message):
    client.LOGGER(__name__, client.name).info(f"🔔 /start RECEIVED from {message.from_user.id}")
    user_id = message.from_user.id

    present = await client.mongodb.present_user(user_id)
    if not present:
        try:
            await client.mongodb.add_user(user_id)
        except Exception as e:
            client.LOGGER(__name__, client.name).warning(f"Error adding a user:\n{e}")

    is_banned = await client.mongodb.is_banned(user_id)
    if is_banned:
        return await message.reply("**You have been banned from using this bot!**")

    # ✅ Referral detection
    text = message.text
    if len(text) > 7 and text.split(" ", 1)[1].startswith("ref_"):
        try:
            referrer_id = int(text.split("ref_")[1])
            if referrer_id != user_id and not present:
                credited = await client.mongodb.add_referral(referrer_id, user_id)
                if credited:
                    try:
                        await client.send_message(
                            chat_id=referrer_id,
                            text=(
                                "<blockquote>✦ ʀᴇꜰᴇʀʀᴀʟ ʙᴏɴᴜs</blockquote>\n\n"
                                "ꜱᴏᴍᴇᴏɴᴇ ᴊᴏɪɴᴇᴅ ᴜsɪɴɢ ʏᴏᴜʀ ʟɪɴᴋ\n"
                                "✦ +20 ᴄʀᴇᴅɪᴛs ᴀᴅᴅᴇᴅ"
                            )
                        )
                    except Exception:
                        pass
        except (ValueError, IndexError):
            pass

    if len(text) > 7:
        try:
            original_payload = text.split(" ", 1)[1]
            base64_string = original_payload

            is_short_link = False
            if base64_string.startswith("yu3elk"):
                base64_string = base64_string[6:-1]
                is_short_link = True

        except IndexError:
            return await message.reply("Invalid command format.")

        is_user_pro = await client.mongodb.is_pro(user_id)
        shortner_enabled = getattr(client, 'shortner_enabled', True)

        if not is_user_pro and user_id not in client.admins and user_id != OWNER_ID and not is_short_link and shortner_enabled:
            try:
                short_link = get_short(f"https://t.me/{client.username}?start=yu3elk{base64_string}7", client)
            except Exception as e:
                client.LOGGER(__name__, client.name).warning(f"Shortener failed: {e}")
                return await message.reply("Couldn't generate short link.")

            short_photo = await client.mongodb.get_message_setting("SHORT_PIC", default="")
            short_caption_template = await client.mongodb.get_message_setting("SHORT_MSG", default="Please complete the steps to get your link.")
            try:
                short_caption = short_caption_template.format(
                    first=message.from_user.first_name,
                    last=message.from_user.last_name,
                    username=None if not message.from_user.username else '@' + message.from_user.username,
                    mention=message.from_user.mention,
                    id=message.from_user.id
                )
            except (KeyError, IndexError):
                short_caption = short_caption_template

            await client.send_photo(
                chat_id=message.chat.id,
                photo=short_photo,
                caption=short_caption,
                reply_markup=InlineKeyboardMarkup([
                    [InlineKeyboardButton("• ᴏᴘᴇɴ ʟɪɴᴋ •", url=short_link)]
                ])
            )
            return

        try:
            string = await decode(base64_string)
            argument = string.split("-")
            ids = []
            source_channel_id = None

            if len(argument) == 3:
                encoded_start = int(argument[1])
                encoded_end = int(argument[2])
                primary_multiplier = abs(client.db)
                start_primary = int(encoded_start / primary_multiplier)
                end_primary = int(encoded_end / primary_multiplier)

                if encoded_start % primary_multiplier == 0 and encoded_end % primary_multiplier == 0:
                    source_channel_id = client.db
                    start = start_primary
                    end = end_primary
                else:
                    db_channels = getattr(client, 'db_channels', {})
                    for channel_id_str in db_channels.keys():
                        channel_id = int(channel_id_str)
                        channel_multiplier = abs(channel_id)
                        start_test = int(encoded_start / channel_multiplier)
                        end_test = int(encoded_end / channel_multiplier)

                        if encoded_start % channel_multiplier == 0 and encoded_end % channel_multiplier == 0:
                            source_channel_id = channel_id
                            start = start_test
                            end = end_test
                            break

                    if source_channel_id is None:
                        source_channel_id = client.db
                        start = start_primary
                        end = end_primary

                ids = range(start, end + 1) if start <= end else list(range(start, end - 1, -1))

            elif len(argument) == 2:
                encoded_msg = int(argument[1])
                if hasattr(client, 'db_channel') and client.db_channel:
                    primary_multiplier = abs(client.db_channel.id)
                    msg_id_primary = int(encoded_msg / primary_multiplier)

                    if encoded_msg % primary_multiplier == 0:
                        source_channel_id = client.db_channel.id
                        ids = [msg_id_primary]
                    else:
                        db_channels = getattr(client, 'db_channels', {})
                        for channel_id_str in db_channels.keys():
                            channel_id = int(channel_id_str)
                            channel_multiplier = abs(channel_id)
                            msg_id_test = int(encoded_msg / channel_multiplier)

                            if encoded_msg % channel_multiplier == 0:
                                source_channel_id = channel_id
                                ids = [msg_id_test]
                                break
                        if source_channel_id is None:
                            source_channel_id = client.db_channel.id if hasattr(client, 'db_channel') else client.db
                            ids = [msg_id_primary]
                else:
                    source_channel_id = client.db
                    ids = [int(encoded_msg / abs(client.db))]

        except Exception as e:
            client.LOGGER(__name__, client.name).warning(f"Error decoding base64: {e}")
            return await message.reply("⚠️ Invalid or expired link.")

        temp_msg = await message.reply("Wait A Sec..")
        messages = []
        try:
            if source_channel_id:
                try:
                    msgs = await client.get_messages(chat_id=source_channel_id, message_ids=list(ids))
                    valid_msgs = [msg for msg in msgs if msg is not None]
                    messages.extend(valid_msgs)
                    if len(valid_msgs) < len(list(ids)):
                        missing_ids = [mid for mid in ids if mid not in {msg.id for msg in valid_msgs}]
                        if missing_ids:
                            additional_messages = await get_messages(client, missing_ids)
                            messages.extend(additional_messages)
                except Exception as e:
                    messages = await get_messages(client, ids)
            else:
                messages = await get_messages(client, ids)
        except Exception as e:
            await temp_msg.edit_text("Something went wrong!")
            client.LOGGER(__name__, client.name).warning(f"Error getting messages: {e}")
            return

        if not messages:
            return await temp_msg.edit("Couldn't find the files in the database.")
        await temp_msg.delete()

        allowed, info = await check_and_track_usage(client, user_id)
        if not allowed:
            await send_limit_nudge(client, message.from_user.id, info["used"], info["limit"])
            return
        if info and not info.get("is_premium", True):
            await show_wait_timer(client, message.from_user.id, info["wait_seconds"], info["used"], info["limit"])

        yugen_msgs = []
        for msg in messages:
            caption_template = await client.mongodb.get_message_setting("CAPTION", default="")
            caption = (
                caption_template.format(previouscaption=msg.caption.html if msg.caption else msg.document.file_name)
                if bool(caption_template) and bool(msg.document)
                else ("" if not msg.caption else msg.caption.html)
            )
            reply_markup = msg.reply_markup if not client.disable_btn else None

            try:
                copied_msg = await msg.copy(
                    chat_id=message.from_user.id,
                    caption=caption,
                    reply_markup=reply_markup,
                    protect_content=client.protect
                )
                yugen_msgs.append(copied_msg)
            except FloodWait as e:
                await asyncio.sleep(e.x)
                copied_msg = await msg.copy(
                    chat_id=message.from_user.id,
                    caption=caption,
                    reply_markup=reply_markup,
                    protect_content=client.protect
                )
                yugen_msgs.append(copied_msg)
            except Exception as e:
                client.LOGGER(__name__, client.name).warning(f"Failed to send message: {e}")
                pass

        if messages and client.auto_del > 0:
            asyncio.create_task(batch_auto_del_notification(
                bot_username=client.username,
                messages=yugen_msgs,
                delay_time=client.auto_del,
                transfer_link=original_payload,
                chat_id=message.from_user.id,
                client=client
            ))
        return

   # Normal start message
    else:
        # Admin ke liye settings button upar, baaki buttons neeche
        buttons = []
        if user_id in client.admins:
            buttons.append([InlineKeyboardButton("sᴇᴛᴛɪɴɢs", callback_data="settings")])
            buttons.append([InlineKeyboardButton("ᴘʀᴇᴠɪᴇᴡ", callback_data="preview_menu")])

        buttons.append([InlineKeyboardButton("ꜰᴇᴀᴛᴜʀᴇs", callback_data="help_page_1")])
        buttons.append([InlineKeyboardButton("ʀᴇꜰᴇʀ & ᴇᴀʀɴ", callback_data="refer_menu")])
        buttons.append([InlineKeyboardButton("ᴀʙᴏᴜᴛ", callback_data="about")])
        buttons.append([InlineKeyboardButton("ᴄʟᴏsᴇ", callback_data="close")])
        
        start_photo = await _pick_random_photo(client, "START", "START_PHOTO")
        start_text = await client.mongodb.get_message_setting("START", default="Welcome, {mention}")

        start_caption = start_text.format(
            first=message.from_user.first_name,
            last=message.from_user.last_name,
            username=None if not message.from_user.username else '@' + message.from_user.username,
            mention=message.from_user.mention,
            id=message.from_user.id
        )

        if start_photo:
            await client.send_photo(
                chat_id=message.chat.id,
                photo=start_photo,
                caption=start_caption,
                message_effect_id=MSG_EFFECT,
                reply_markup=InlineKeyboardMarkup(buttons)
            )
        else:
            await client.send_message(
                chat_id=message.chat.id,
                text=start_caption,
                message_effect_id=MSG_EFFECT,
                reply_markup=InlineKeyboardMarkup(buttons)
            )
        return

#===============================================================#

@Client.on_message(filters.command('request') & filters.private)
async def request_command(client: Client, message: Message):
    user_id = message.from_user.id
    is_admin = user_id in client.admins
    is_user_premium = await client.mongodb.is_pro(user_id)

    if is_admin or user_id == OWNER_ID:
        await message.reply_text("🔹 **You are my sensei!**\nThis command is only for users.")
        return

    if not is_user_premium:
        reply_markup = InlineKeyboardMarkup([
            [InlineKeyboardButton("💎 Upgrade to Premium", callback_data="ph_plans")]
        ])
        await message.reply(
            "❌ **You are not a premium user.**\nUpgrade to premium to access this feature.",
            reply_markup=reply_markup
        )
        return

    if len(message.command) < 2:
        await message.reply("⚠️ **Send me your request in this format:**\n`/request Your_Request_Here`")
        return

    requested = " ".join(message.command[1:])

    owner_message = (
        f"📩 **New Request from {message.from_user.mention}**\n\n"
        f"🆔 User ID: `{user_id}`\n"
        f"📝 Request: `{requested}`"
    )

    await client.send_message(OWNER_ID, owner_message)
    await message.reply("✅ **Thanks for your request!**\nYour request will be reviewed soon. Please wait.")

#===============================================================#

@Client.on_message(filters.command('profile') & filters.private)
async def my_plan(client: Client, message: Message):
    user_id = message.from_user.id
    is_admin = user_id in client.admins

    if is_admin or user_id == OWNER_ID:
        await message.reply_text("🔹 You're my sensei! This command is only for users.")
        return

    is_user_premium = await client.mongodb.is_pro(user_id)

    if is_user_premium:
        await message.reply_text(
            "**👤 Profile Information:**\n\n"
            "🔸 Ads: Disabled\n"
            "🔸 Plan: Premium\n"
            "🔸 Request: Enabled\n\n"
            "🌟 You're a Premium User!"
        )
    else:
        await message.reply_text(
            "**👤 Profile Information:**\n\n"
            "🔸 Ads: Enabled\n"
            "🔸 Plan: Free\n"
            "🔸 Request: Disabled\n\n"
            "🔓 Unlock Premium to get more benefits\n"
            "Contact: @PROAXBI" 
        )