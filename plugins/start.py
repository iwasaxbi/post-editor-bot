from helper.helper_func import *
from pyrogram import Client, filters
from pyrogram.types import Message, InlineKeyboardMarkup, InlineKeyboardButton, CallbackQuery
from pyrogram.errors import FloodWait
import humanize
from config import MSG_EFFECT, OWNER_ID
from plugins.shortner import get_short
from helper.helper_func import get_messages, force_sub, decode, batch_auto_del_notification
import asyncio

#===============================================================#

@Client.on_message(filters.command('start') & filters.private)
@force_sub
async def start_command(client: Client, message: Message):
    user_id = message.from_user.id

    # 1. Add user if not present
    present = await client.mongodb.present_user(user_id)
    if not present:
        try:
            await client.mongodb.add_user(user_id)
        except Exception as e:
            client.LOGGER(__name__, client.name).warning(f"Error adding a user:\n{e}")

    # 2. Check if banned
    is_banned = await client.mongodb.is_banned(user_id)
    if is_banned:
        return await message.reply("**You have been banned from using this bot!**")

    text = message.text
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

        # 3. Check premium status
        is_user_pro = await client.mongodb.is_pro(user_id)
        
        # 4. Check if shortner is enabled
        shortner_enabled = getattr(client, 'shortner_enabled', True)

        # 5. If user is not premium AND shortner is enabled, send short URL and return
        if not is_user_pro and user_id != OWNER_ID and not is_short_link and shortner_enabled:
            try:
                short_link = get_short(f"https://t.me/{client.username}?start=yu3elk{base64_string}7", client)
            except Exception as e:
                client.LOGGER(__name__, client.name).warning(f"Shortener failed: {e}")
                return await message.reply("Couldn't generate short link.")

            short_photo = client.messages.get("SHORT_PIC", "")
            short_caption = client.messages.get("SHORT_MSG", "")
            tutorial_link = getattr(client, 'tutorial_link', "https://t.me/How_to_Download_7x/26")

            await client.send_photo(
                chat_id=message.chat.id,
                photo=short_photo,
                caption=short_caption,
                reply_markup=InlineKeyboardMarkup([
                    [
                        InlineKeyboardButton("• ᴏᴘᴇɴ ʟɪɴᴋ", url=short_link),
                        InlineKeyboardButton("ᴛᴜᴛᴏʀɪᴀʟ •", url=tutorial_link)
                    ],
                    [
                        InlineKeyboardButton(" • ʙᴜʏ ᴘʀᴇᴍɪᴜᴍ •", url="https://t.me/PROAXBI")
                    ]
                ])
            )
            return  # prevent sending actual files

        # 6. Decode and prepare file IDs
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
                    client.LOGGER(__name__, client.name).info(f"Decoded batch from primary channel {source_channel_id}: {start}-{end}")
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
                            client.LOGGER(__name__, client.name).info(f"Decoded batch from secondary channel {source_channel_id}: {start}-{end}")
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

        # 7. Get messages from the specific source channel first
        temp_msg = await message.reply("Wait A Sec..")
        messages = []

        try:
            if source_channel_id:
                client.LOGGER(__name__, client.name).info(f"Trying to get messages from source channel: {source_channel_id}")
                try:
                    msgs = await client.get_messages(
                        chat_id=source_channel_id,
                        message_ids=list(ids)
                    )
                    valid_msgs = [msg for msg in msgs if msg is not None]
                    messages.extend(valid_msgs)
                    client.LOGGER(__name__, client.name).info(f"Found {len(valid_msgs)} messages from source channel {source_channel_id}")
                    
                    if len(valid_msgs) < len(list(ids)):
                        missing_ids = [mid for mid in ids if mid not in {msg.id for msg in valid_msgs}]
                        if missing_ids:
                            client.LOGGER(__name__, client.name).info(f"Missing {len(missing_ids)} messages, trying fallback system")
                            additional_messages = await get_messages(client, missing_ids)
                            messages.extend(additional_messages)
                            client.LOGGER(__name__, client.name).info(f"Found {len(additional_messages)} additional messages from fallback")
                except Exception as e:
                    client.LOGGER(__name__, client.name).warning(f"Error getting messages from source channel {source_channel_id}: {e}")
                    messages = await get_messages(client, ids)
            else:
                client.LOGGER(__name__, client.name).info("No specific source channel identified, using multi-channel fallback")
                messages = await get_messages(client, ids)
        except Exception as e:
            await temp_msg.edit_text("Something went wrong!")
            client.LOGGER(__name__, client.name).warning(f"Error getting messages: {e}")
            return

        if not messages:
            return await temp_msg.edit("Couldn't find the files in the database.")
        await temp_msg.delete()

        yugen_msgs = []
        for msg in messages:
            caption = (
                client.messages.get('CAPTION', '').format(
                    previouscaption=msg.caption.html if msg.caption else msg.document.file_name
                ) if bool(client.messages.get('CAPTION', '')) and bool(msg.document)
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

        # 8. Auto delete timer
        if messages and client.auto_del > 0:
            transfer_link = original_payload
            asyncio.create_task(batch_auto_del_notification(
                bot_username=client.username,
                messages=yugen_msgs,
                delay_time=client.auto_del,
                transfer_link=transfer_link,
                chat_id=message.from_user.id,
                client=client
            ))
        return

    # 9. Normal start message
    else:
        buttons = [[InlineKeyboardButton("• ʜᴇʟᴘ •", callback_data="about"), InlineKeyboardButton("• ᴄʟᴏsᴇ •", callback_data='close')]]
        
        # Yahan callback_data ko badal kar unique 'open_settings_panel' kar diya hai
        if user_id in client.admins or user_id == OWNER_ID:
            buttons.insert(0, [InlineKeyboardButton("⛩️ sᴇᴛᴛɪɴɢs ⛩️", callback_data="open_settings_panel")])

        photo = client.messages.get("START_PHOTO", "")
        
        start_caption = (
            f"ʜᴇʟʟᴏ {message.from_user.mention} 🍷🍂,\n"
            f"<blockquote>**ɪ'ᴍ ᴊᴜsᴛ ᴀ sɪᴍᴘʟᴇ ʟɪɴᴋs sʜᴀʀᴇ ʙᴏᴛ.**</blockquote>\n\n"
            f"<blockquote>**❝ɪ ᴄᴀɴ sʜᴀʀᴇ ᴄʜᴀɴɴᴇʟ ʟɪɴᴋs ᴛᴏ ᴋᴇᴇᴘ ᴀᴅᴍɪɴ ᴄʜᴀɴɴᴇʟs sᴀғᴇ ғʀᴏᴍ ᴄᴏᴘʏʀɪɢʜᴛ❞.**</blockquote>\n\n"
            f"<blockquote>— **ᴀxʙɪ (ᴍʏ ᴏᴡɴᴇʀ)** 🥂</blockquote>"
        )

        if photo:
            await client.send_photo(
                chat_id=message.chat.id,
                photo=photo,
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
        await message.reply_text("🔹 **ʏᴏᴜ ᴀʀᴇ ᴍʏ sᴇɴsᴇɪ!**\nᴛʜɪs ᴄᴏᴍᴍᴀɴᴅ ɪs ᴏɴʟʏ ғᴏʀ ᴜsᴇʀs.")
        return

    if not is_user_premium: 
        BUTTON_URL = "https://t.me/PROAXBI"
        reply_markup = InlineKeyboardMarkup([
            [InlineKeyboardButton("💎 ᴜᴘɢʀᴀᴅᴇ ᴛᴏ ᴘʀᴇᴍɪᴜᴍ", url=BUTTON_URL)]
        ])
        await message.reply(
            "❌ **ʏᴏᴜ ᴀʀᴇ ɴᴏᴛ ᴀ ᴘʀᴇᴍɪᴜᴍ ᴜsᴇʀ.**\nᴜᴘɢʀᴀᴅᴇ ᴛᴏ ᴘʀᴇᴍɪᴜᴍ ᴛᴏ ᴀᴄᴄᴇss ᴛʜɪs ғᴇᴀᴛᴜʀᴇ.",
            reply_markup=reply_markup
        )
        return

    if len(message.command) < 2:
        await message.reply("⚠️ **sᴇɴᴅ ᴍᴇ ʏᴏᴜʀ ʀᴇǫᴜᴇsᴛ ɪɴ ᴛʜɪs ғᴏʀᴍᴀᴛ:**\n`/request Your_Request_Here`")
        return

    requested = " ".join(message.command[1:])

    owner_message = (
        f"📩 **ɴᴇᴡ ʀᴇǫᴜᴇsᴛ ғʀᴏᴍ {message.from_user.mention}**\n\n"
        f"🆔 ᴜsᴇʀ ɪᴅ: `{user_id}`\n"
        f"📝 ʀᴇǫᴜᴇsᴛ: `{requested}`"
    )

    await client.send_message(OWNER_ID, owner_message)
    await message.reply("✅ **ᴛʜᴀɴᴋs ғᴏʀ ʏᴏᴜʀ ʀᴇǫᴜᴇsᴛ!**\nʏᴏᴜʀ ʀᴇǫᴜᴇsᴛ ᴡɪʟʟ ʙᴇ ʀᴇᴠɪᴇᴡᴇᴅ sᴏᴏɴ. ᴘʟᴇᴀsᴇ ᴡᴀɪᴛ.")

#===============================================================#

@Client.on_message(filters.command('profile') & filters.private)
async def my_plan(client: Client, message: Message):
    user_id = message.from_user.id
    is_admin = user_id in client.admins

    if is_admin or user_id == OWNER_ID:
        await message.reply_text("🔹 ʏᴏᴜ'ʀᴇ ᴍʏ sᴇɴsᴇɪ! ᴛʜɪs ᴄᴏᴍᴍᴀɴᴅ ɪs ᴏɴʟʏ ғᴏʀ ᴜsᴇʀs.")
        return
    
    is_user_premium = await client.mongodb.is_pro(user_id)

    if is_user_premium:
        await message.reply_text(
            "**👤 ᴘʀᴏғɪʟᴇ ɪɴғᴏʀᴍᴀᴛɪᴏɴ:**\n\n"
            "🔸 ᴀᴅs: ᴅɪsᴀʙʟᴇᴅ\n"
            "🔸 ᴘʟᴀɴ: ᴘʀᴇᴍɪᴜᴍ\n"
            "🔸 ʀᴇǫᴜᴇsᴛ: ᴇɴᴀʙʟᴇᴅ\n\n"
            "🌟 ʏᴏᴜ'ʀᴇ ᴀ ᴘʀᴇᴍɪᴜᴍ ᴜsᴇʀ!"
        )
    else:
        await message.reply_text(
            f"**👤 ᴘʀᴏғɪʟᴇ ɪɴғᴏʀᴍᴀᴛɪᴏɴ:**\n\n"
            f"🔸 ᴀᴅs: ᴇɴᴀʙʟᴇᴅ\n"
            f"🔸 ᴘʟᴀɴ: ғʀᴇᴇ\n"
            f"🔸 ʀᴇǫᴜᴇsᴛ: ᴅɪsᴀʙʟᴇᴅ\n\n"
            f"🔓 ᴜɴʟᴏᴄᴋ ᴘʀᴇᴍɪᴜᴍ ᴛᴏ ɢᴇᴛ ᴍᴏʀᴇ ʙᴇɴᴇғɪᴛs\n"
            f"ᴄᴏɴᴛᴀᴄᴛ: @PROAXBI"
        )

#========================== CALLBACK QUERIES ==========================#

@Client.on_callback_query(filters.regex(r'^about$'))
async def about_callback(client: Client, callback_query: CallbackQuery):
    about_text = (
        "<blockquote>🍁 **ᴀʙᴏᴜᴛ ᴛʜɪs ʙᴏᴛ** 🍷\n\n"
        "❝ᴏʏᴀ ᴏʏᴀ? sᴏ ʏᴏᴜ ᴡᴀɴᴛ ᴛᴏ ᴋɴᴏᴡ ʜᴏᴡ ᴛʜɪs sʏsᴛᴇᴍ ᴡᴏʀᴋs? ɪᴛ ꜰᴏʟʟᴏᴡs ᴀ sᴛʀɪᴄᴛ ᴀɴᴅ sɪᴍᴘʟᴇ ᴘʀᴏᴛᴏᴄᴏʟ.❞ 🌌✨\n\n"
        "⚙️ **ʜᴏᴡ ɪᴛ ᴡᴏʀᴋs (ɪɴ ᴅᴇᴛᴀɪʟ):**\n\n"
        "● **sᴛᴇᴘ 1: ᴄʟɪᴄᴋ ᴛʜᴇ ʟɪɴᴋ** 📜\n"
        "ʏᴏᴜ ɴᴇᴇᴅ ᴛᴏ ᴄʟɪᴄᴋ ᴏɴ ᴀ sʜᴀʀᴇᴅ ʙᴏᴛ ʟɪɴᴋ ꜰʀᴏᴍ ᴀɴʏ ᴄʜᴀɴɴᴇʟ. ᴛʜɪs ʟɪɴᴋ ᴄᴏɴᴛᴀɪɴs ᴀ sᴇᴄʀᴇᴛ ᴄᴏᴅᴇ ꜰᴏʀ ʏᴏᴜʀ ꜰɪʟᴇs.\n\n"
        "● **sᴛᴇᴘ 2: sᴛᴀʀᴛ ᴛʜᴇ ʙᴏᴛ** 🚀\n"
        "ᴡʜᴇɴ ʏᴏᴜ ᴄʟɪᴄᴋ ᴛʜᴇ ʟɪɴᴋ, ɪᴛ ᴡɪʟʟ ᴏᴘᴇɴ ᴛʜɪs ᴄʜᴀᴛ. ᴊᴜsᴛ ᴘʀᴇss ᴛʜᴇ **sᴛᴀʀᴛ** ʙᴜᴛᴛᴏɴ ᴛᴏ ᴀᴄᴛɪᴠᴀᴛᴇ ᴛʜᴇ sʏsᴛᴇᴍ.\n\n"
        "● **sᴛᴇᴘ 3: ꜰɪʟᴇ ᴅᴇʟɪᴠᴇʀʏ** 📦\n"
        "ᴛʜᴇ ʙᴏᴛ ᴡɪʟʟ ɪɴsᴛᴀɴᴛʟʏ ꜰᴇᴛᴄʜ ʏᴏᴜʀ ꜰɪʟᴇs ꜰʀᴏᴍ ᴏᴜʀ sᴇᴄᴜʀᴇ ᴅᴀᴛᴀʙᴀsᴇ ᴠᴀᴜʟᴛ ᴀɴᴅ sᴇɴᴅ ᴛʜᴇᴍ ᴅɪʀᴇᴄᴛʟʏ ᴛᴏ ʏᴏᴜ.\n\n"
        "● **sᴛᴇᴘ 4: ᴀᴜᴛᴏ-ᴅᴇʟᴇᴛᴇ** ⏳\n"
        "ᴛʜᴇ ʙᴏᴛ ᴡɪʟʟ ᴀᴜᴛᴏᴍᴀᴛɪᴄᴀʟʟʏ ᴅᴇʟᴇᴛᴇ ᴛʜᴇ sᴇɴᴛ ꜰɪʟᴇs ᴀꜰᴛᴇʀ sᴏᴍᴇ ᴛɪᴍᴇ. sᴏ, ᴍᴀᴋᴇ sᴜʀᴇ ᴛᴏ ꜰᴏʀᴡᴀʀᴅ ᴛʜᴇᴍ ǫᴜɪᴄᴋʟʏ!\n\n"
        "*“ɢᴜᴀʀᴅɪɴɢ ʏᴏᴜʀ ᴄʜᴀɴɴᴇʟs ꜰʀᴏᴍ ᴛʜᴇ sʜᴀᴅᴏᴡs ᴡɪᴛʜ ᴀʙsᴏʟᴜᴛᴇ ᴘʀᴇᴄɪsɪᴏɴ.”* 🛡️\n\n"
        "• **ᴍᴀɴᴀɢᴇᴅ ʙʏ** : @PROAXBI\n"
        "— **ʜᴏsᴛᴇᴅ ʙʏ ᴀxʙɪ** 🥂</blockquote>"
    )
    back_button = [[InlineKeyboardButton("• ʙᴀᴄᴋ •", callback_data="back_to_start")]]
    await callback_query.message.edit_text(text=about_text, reply_markup=InlineKeyboardMarkup(back_button))

@Client.on_callback_query(filters.regex(r'^back_to_start$'))
async def back_to_start_callback(client: Client, callback_query: CallbackQuery):
    user_id = callback_query.from_user.id
    buttons = [[InlineKeyboardButton("• ʜᴇʟᴘ •", callback_data="about"), InlineKeyboardButton("• ᴄʟᴏsᴇ •", callback_data='close')]]
    if user_id in client.admins or user_id == OWNER_ID:
        buttons.insert(0, [InlineKeyboardButton("⛩️ sᴇᴛᴛɪɴɢs ⛩️", callback_data="open_settings_panel")])
        
    start_caption = (
        f"ʜᴇʟʟᴏ {callback_query.from_user.mention} 🍷🍂,\n"
        f"<blockquote>**ɪ'ᴍ ᴊᴜsᴛ ᴀ sɪᴍᴘʟᴇ ʟɪɴᴋs sʜᴀʀᴇ ʙᴏᴛ.**</blockquote>\n\n"
        f"<blockquote>**❝ɪ ᴄᴀɴ sʜᴀʀᴇ ᴄʜᴀɴɴᴇʟ ʟɪɴᴋs ᴛᴏ ᴋᴇᴇᴘ ᴀᴅᴍɪɴ ᴄʜᴀɴɴᴇʟs sᴀғᴇ ғʀᴏᴍ ᴄᴏᴘʏʀɪɢʜᴛ❞.**</blockquote>\n\n"
        f"<blockquote>— **ᴀxʙɪ (ᴍʏ ᴏᴡɴᴇʀ)** 🥂</blockquote>"
    )
    await callback_query.message.edit_text(text=start_caption, reply_markup=InlineKeyboardMarkup(buttons))

# Yahan regex filter ko strict 'open_settings_panel' par set kiya hai taaki conflict na ho
@Client.on_callback_query(filters.regex(r'^open_settings_panel$'))
async def settings_callback(client: Client, callback_query: CallbackQuery):
    user_id = callback_query.from_user.id
    if user_id not in client.admins and user_id != OWNER_ID:
        return await callback_query.answer("❌ ᴛʜɪs ᴘᴀɴᴇʟ ɪs ᴏɴʟʏ ꜰᴏʀ sᴇɴsᴇɪ!", show_alert=True)
        
    shortner_status = "🟢 ᴇɴᴀʙʟᴇᴅ" if getattr(client, 'shortner_enabled', True) else "🔴 ᴅɪsᴀʙʟᴇᴅ"
    protect_status = "🟢 ᴏɴ" if getattr(client, 'protect', False) else "🔴 ᴏꜰꜰ"
    auto_del_time = f"⏱️ {client.auto_del}s" if getattr(client, 'auto_del', 0) > 0 else "🔴 ᴏꜰꜰ"

    settings_text = (
        "<blockquote>⛩️ **ᴍᴀsᴛᴇʀ sᴇᴛᴛɪɴɢs ᴘᴀɴᴇʟ** ⛩️\n\n"
        "❝ᴡᴇʟᴄᴏᴍᴇ ʙᴀᴄᴋ, sᴇɴsᴇɪ. ʜᴇʀᴇ ʏᴏᴜ ᴄᴀɴ ᴄᴏɴᴛʀᴏʟ ᴛʜᴇ ᴄᴏʀᴇ ꜰᴜɴᴄᴛɪᴏɴs ᴏꜰ ʏᴏᴜʀ sʏsᴛᴇᴍ ɪɴ ʀᴇᴀʟ-ᴛɪᴍᴇ.❞\n\n"
        "⚙️ **<b>ᴄᴜʀʀᴇɴᴛ ᴄᴏɴꜰɪɢᴜʀᴀᴛɪᴏɴ:</b>**\n"
        f"● **sʜᴏʀᴛᴇɴᴇʀ :** {shortner_status}\n"
        f"● **ꜰɪʟᴇ ᴘʀᴏᴛᴇᴄᴛ :** {protect_status}\n"
        f"● **ᴀᴜᴛᴏ ᴅᴇʟᴇᴛᴇ :** {auto_del_time}</blockquote>"
    )
    buttons = [
        [
            InlineKeyboardButton("• sʜᴏʀᴛᴇɴᴇʀ •", callback_data="toggle_shortner"),
            InlineKeyboardButton("• ᴘʀᴏᴛᴇᴄᴛ •", callback_data="toggle_protect")
        ],
        [InlineKeyboardButton("• ʙᴀᴄᴋ ᴛᴏ ᴍᴇɴᴜ •", callback_data="back_to_start")]
    ]
    await callback_query.message.edit_text(text=settings_text, reply_markup=InlineKeyboardMarkup(buttons))

@Client.on_callback_query(filters.regex(r'^toggle_shortner$|^toggle_protect$'))
async def toggles_callback(client: Client, callback_query: CallbackQuery):
    user_id = callback_query.from_user.id
    if user_id not in client.admins and user_id != OWNER_ID:
        return await callback_query.answer("❌ ᴀᴄᴄᴇss ᴅᴇɴɪᴇᴅ!", show_alert=True)
        
    data = callback_query.data
    if data == "toggle_shortner":
        current = getattr(client, 'shortner_enabled', True)
        client.shortner_enabled = not current
        await callback_query.answer("⚙️ sʜᴏʀᴛɴᴇʀ sᴛᴀᴛᴜs ᴜᴘᴅᴀᴛᴇᴅ!")
    elif data == "toggle_protect":
        current = getattr(client, 'protect', False)
        client.protect = not current
        await callback_query.answer("🛡️ ᴘʀᴏᴛᴇᴄᴛ sᴛᴀᴛᴜs ᴜᴘᴅᴀᴛᴇᴅ!")
        
    # Refresh settings panel dynamically
    shortner_status = "🟢 ᴇɴᴀʙʟᴇᴅ" if getattr(client, 'shortner_enabled', True) else "🔴 ᴅɪsᴀʙʟᴇᴅ"
    protect_status = "🟢 ᴏɴ" if getattr(client, 'protect', False) else "🔴 ᴏꜰꜰ"
    auto_del_time = f"⏱️ {client.auto_del}s" if getattr(client, 'auto_del', 0) > 0 else "🔴 ᴏꜰꜰ"

    settings_text = (
        "<blockquote>⛩️ **ᴍᴀsᴛᴇʀ sᴇᴛᴛɪɴɢs ᴘᴀɴᴇʟ** ⛩️\n\n"
        "❝ᴡᴇʟᴄᴏᴍᴇ ʙᴀᴄᴋ, sᴇɴsᴇɪ. ʜᴇʀᴇ ʏᴏᴜ ᴄᴀɴ ᴄᴏɴᴛʀᴏʟ ᴛʜᴇ ᴄᴏʀᴇ ꜰᴜɴᴄᴛɪᴏɴs ᴏꜰ ʏᴏᴜʀ sʏsᴛᴇᴍ ɪɴ ʀᴇᴀʟ-ᴛɪᴍᴇ.❞\n\n"
        "⚙️ **<b>ᴄᴜʀʀᴇɴᴛ ᴄᴏɴꜰɪɢᴜʀᴀᴛɪᴏɴ:</b>**\n"
        f"● **sʜᴏʀᴛᴇɴᴇʀ :** {shortner_status}\n"
        f"● **ꜰɪʟᴇ ᴘʀᴏᴛᴇᴄᴛ :** {protect_status}\n"
        f"● **ᴀᴜᴛᴏ ᴅᴇʟᴇᴛᴇ :** {auto_del_time}</blockquote>"
    )
    buttons = [
        [
            InlineKeyboardButton("• sʜᴏʀᴛᴇɴᴇʀ •", callback_data="toggle_shortner"),
            InlineKeyboardButton("• ᴘʀᴏᴛᴇᴄᴛ •", callback_data="toggle_protect")
        ],
        [InlineKeyboardButton("• ʙᴀᴄᴋ ᴛᴏ ᴍᴇɴᴜ •", callback_data="back_to_start")]
    ]
    await callback_query.message.edit_text(text=settings_text, reply_markup=InlineKeyboardMarkup(buttons))

@Client.on_callback_query(filters.regex(r'^close$'))
async def close_callback(client: Client, callback_query: CallbackQuery):
    await callback_query.message.delete()
    await callback_query.answer("ᴄʟᴏsᴇᴅ!")