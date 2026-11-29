from helper.helper_func import *
from helper.bot_api import api_btn, send_styled_photo, send_styled_message
from pyrogram import Client, filters
from pyrogram.types import Message, InlineKeyboardMarkup, InlineKeyboardButton
from pyrogram.errors import FloodWait
from pyrogram.enums import ChatAction
import humanize
import random
import asyncio
import time
from config import MSG_EFFECT, OWNER_ID

try:
    from plugins.premium_hooks import check_and_track_usage, show_wait_timer, send_limit_nudge
    from plugins.shortner import get_short
    from helper.helper_func import (
        get_messages, force_sub, decode, batch_auto_del_notification,
        delete_last_menu, track_menu, send_or_edit_menu, clear_pending_listener
    )
except Exception as e:
    print(f"❌ CRITICAL IMPORT ERROR IN START.PY: {e}")


# 2-minute RAM cache for start/menu photos
_PHOTO_CACHE = {}
_PHOTO_CACHE_TTL = 120


async def _pick_random_photo(client, photo_type: str, fallback_key: str) -> str:
    now = time.monotonic()
    entry = _PHOTO_CACHE.get(photo_type)

    if not entry or (now - entry["ts"]) >= _PHOTO_CACHE_TTL:
        pool = []
        try:
            pool = await client.mongodb.get_random_photos(photo_type) or []
        except Exception as e:
            client.LOGGER(__name__, client.name).warning(f"Random photo pool fetch failed for {photo_type}: {e}")

        fallback = ""
        if not pool:
            try:
                fallback = await client.mongodb.get_message_setting(fallback_key, default="")
            except Exception:
                fallback = ""

        entry = {
            "pool": list(pool),
            "fallback": fallback,
            "last": entry["last"] if entry else None,
            "ts": now,
        }
        _PHOTO_CACHE[photo_type] = entry

    pool = entry["pool"]
    if pool:
        if len(pool) > 1:
            choices = [p for p in pool if p != entry["last"]] or pool
        else:
            choices = pool
        chosen = random.choice(choices)
        entry["last"] = chosen
        return chosen

    return entry["fallback"]


async def _sync_user_bg(client: Client, user, referrer_id: int = None):
    user_id = user.id
    try:
        present = await client.mongodb.present_user(user_id)
        if not present:
            await client.mongodb.add_user(
                user_id,
                username=user.username,
                first_name=user.first_name
            )
            if referrer_id and referrer_id != user_id:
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
        else:
            await client.mongodb.update_user_info(
                user_id,
                username=user.username,
                first_name=user.first_name
            )
    except Exception as e:
        client.LOGGER(__name__, client.name).warning(f"Background user sync error: {e}")


@Client.on_message(filters.command('start') & filters.private, group=-1)
@force_sub
async def start_command(client: Client, message: Message):
    # 🚀 BRIDGE LOGIC: Manga Request Handler
    if message.text and "manga_" in message.text:
        try:
            batch_id = message.text.split("manga_")[1]
            batch_data = await client.mongodb.get_manga_file_data(batch_id)
            if batch_data and "file_id" in batch_data:
                await client.send_cached_media(
                    chat_id=message.from_user.id,
                    file_id=batch_data["file_id"],
                    caption=f"◈ <b>{batch_data.get('title', 'Manga')}</b> ◈\n\n➣ <i>Enjoy your read!</i>"
                )
                return
        except Exception as e:
            client.LOGGER(__name__, client.name).warning(f"Bridge Error: {e}")

    client.LOGGER(__name__, client.name).info(f"🔔 /start RECEIVED from {message.from_user.id}")
    user_id = message.from_user.id

    asyncio.create_task(clear_pending_listener(client, user_id))
    asyncio.create_task(message.delete())

    is_banned = await client.mongodb.is_banned(user_id)
    if is_banned:
        return await message.reply("**You have been banned from using this bot!**")

    parts = message.command if message.command else (message.text.split(maxsplit=1) if message.text else [])
    payload = parts[1].strip() if len(parts) > 1 else ""   
    referrer_id = None

    if payload.startswith("ref_"):
        try:
            referrer_id = int(payload.split("ref_", 1)[1])
        except Exception:
            referrer_id = None
        payload = ""

    asyncio.create_task(_sync_user_bg(client, message.from_user, referrer_id))

    if payload:
        original_payload = payload
        base64_string = original_payload
        is_short_link = False
        if base64_string.startswith("yu3elk"):
            base64_string = base64_string[6:-1]
            is_short_link = True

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
            await client.send_photo(
                chat_id=message.chat.id,
                photo=short_photo,
                caption=short_caption_template,
                reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("• ᴏᴘᴇɴ ʟɪɴᴋ •", url=short_link)]])
            )
            return

        try:
            string = await decode(base64_string)

            if string.startswith("cbatch2-"):
                batch_id = string.split("cbatch2-", 1)[1]
                batch_data = await client.mongodb.get_recent_batch(batch_id)
                if not batch_data:
                    return await message.reply("⚠️ Invalid or expired link.")
                source_channel_id = batch_data["channel_id"]
                ids = batch_data["message_ids"]
            elif string.startswith("cbatch-"):
                parts = string.split("-")
                source_channel_id = -int(parts[1])
                ids = [int(x) for x in parts[2].split("_")]
            else:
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
                            messages.extend(await get_messages(client, missing_ids))
                except Exception:
                    messages = await get_messages(client, ids)
            else:
                messages = await get_messages(client, ids)
        except Exception as e:
            await temp_msg.edit_text("Something went wrong!")
            client.LOGGER(__name__, client.name).warning(f"Error: {e}")
            return

        if not messages:
            return await temp_msg.edit("Couldn't find the files.")
        await temp_msg.delete()

        allowed, info = await check_and_track_usage(client, user_id)
        if not allowed:
            await send_limit_nudge(client, message.from_user.id, info["used"], info["limit"])
            return
        if info and not info.get("is_premium", True):
            await show_wait_timer(client, message.from_user.id, info["wait_seconds"], info["used"], info["limit"])

        try:
            await client.send_chat_action(chat_id=message.from_user.id, action=ChatAction.UPLOAD_DOCUMENT)
        except Exception:
            pass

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
                client.LOGGER(__name__, client.name).warning(f"Failed to send: {e}")

        if messages and client.auto_del > 0:
            asyncio.create_task(
                batch_auto_del_notification(
                    bot_username=client.username,
                    messages=yugen_msgs,
                    delay_time=client.auto_del,
                    transfer_link=original_payload,
                    chat_id=message.from_user.id,
                    client=client
                )
            )
        return

    else:
        api_buttons = []
        fallback_buttons = []

        if user_id in client.admins or user_id == OWNER_ID:
            api_buttons.append([
                api_btn("⚙ sᴇᴛᴛɪɴɢs", callback_data="settings"),
                api_btn("◎ ᴘʀᴇᴠɪᴇᴡ", callback_data="preview_menu")
            ])
            fallback_buttons.append([
                InlineKeyboardButton("⚙ sᴇᴛᴛɪɴɢs", callback_data="settings"),
                InlineKeyboardButton("◎ ᴘʀᴇᴠɪᴇᴡ", callback_data="preview_menu")
            ])

        api_buttons.append([
            api_btn("◈ ʜᴏᴡ ᴛᴏ ᴜsᴇ", callback_data="how_to_use", style="primary"),
            api_btn("❖ ᴄʜᴀɴɴᴇʟs", callback_data="channels_menu", style="primary")
        ])
        api_buttons.append([
            api_btn("✕ ᴄʟᴏsᴇ ɪᴛ", callback_data="close", style="danger")
        ])

        fallback_buttons.append([
            InlineKeyboardButton("◈ ʜᴏᴡ ᴛᴏ ᴜsᴇ", callback_data="how_to_use"),
            InlineKeyboardButton("❖ ᴄʜᴀɴɴᴇʟs", callback_data="channels_menu")
        ])
        fallback_buttons.append([
            InlineKeyboardButton("✕ ᴄʟᴏsᴇ ɪᴛ", callback_data="close")
        ])

        start_caption = (
            "<b>↻ ꜰɪʟᴇ sʜᴀʀᴇ ʙᴏᴛ</b>\n\n"
            "<blockquote>◈ ᴡᴇʟᴄᴏᴍᴇ ᴛᴏ ᴛʜᴇ ꜰɪʟᴇ sʜᴀʀɪɴɢ ᴀᴜᴛᴏᴍᴀᴛɪᴏɴ ʙᴏᴛ, "
            "ᴍᴀɴᴀɢᴇ ʏᴏᴜʀ ᴘʀᴇꜰᴇʀᴇɴᴄᴇs ꜰʀᴏᴍ ᴛʜᴇ ʙᴜᴛᴛᴏɴs ʙᴇʟᴏᴡ..</blockquote>"
        )

        start_photo = await _pick_random_photo(client, "START", "START_PHOTO")
        try:
            await send_or_edit_menu(
                client=client,
                chat_id=message.chat.id,
                user_id=user_id,
                photo=start_photo,
                caption=start_caption,
                api_keyboard=api_buttons,
                fallback_keyboard=fallback_buttons,
               message_effect_id=MSG_EFFECT,
                force_new=True
            )
        except Exception as e:
            client.LOGGER(__name__, client.name).error(f"send_or_edit_menu failed on /start: {e}")
            markup = InlineKeyboardMarkup(fallback_buttons)
            try:
                if start_photo:
                    sent = await client.send_photo(
                        chat_id=message.chat.id,
                        photo=start_photo,
                        caption=start_caption,
                        reply_markup=markup
                    )
                else:
                    sent = await client.send_message(
                        chat_id=message.chat.id,
                        text=start_caption,
                        reply_markup=markup
                    )
                await track_menu(client, user_id, sent.id)
            except Exception as fallback_e:
                client.LOGGER(__name__, client.name).error(f"Start menu fallback also failed: {fallback_e}")
                await client.send_message(
                    chat_id=message.chat.id,
                    text=start_caption,
                    reply_markup=markup
                )

        message.stop_propagation()
        return
