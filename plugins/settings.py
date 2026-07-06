from pyrogram import Client, filters
from pyrogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from pyrogram.errors.pyromod import ListenerTimeout
from config import OWNER_ID
import humanize

#===============================================================#

@Client.on_callback_query(filters.regex("^settings$"))
async def settings(client, query):
    total_fsub = len(client.fsub_dict)
    request_enabled = sum(1 for data in client.fsub_dict.values() if data[2])
    timer_enabled = sum(1 for data in client.fsub_dict.values() if data[3] > 0)
    total_db_channels = len(getattr(client, 'db_channels', {}))
    primary_db = getattr(client, 'primary_db_channel', client.db)

    msg = f"""<blockquote>✦ sᴇᴛᴛɪɴɢs ᴏғ @{client.username}</blockquote>
›› **ꜰꜱᴜʙ ᴄʜᴀɴɴᴇʟs:** `{total_fsub}` (ʀᴇǫᴜᴇsᴛ: {request_enabled}, ᴛɪᴍᴇʀ: {timer_enabled})
›› **ᴅʙ ᴄʜᴀɴɴᴇʟs:** `{total_db_channels}` (ᴘʀɪᴍᴀʀʏ: `{primary_db}`)
›› **ᴀᴜᴛᴏ ᴅᴇʟᴇᴛᴇ ᴛɪᴍᴇʀ:** `{client.auto_del}`
›› **ᴘʀᴏᴛᴇᴄᴛ ᴄᴏɴᴛᴇɴᴛ:** `{"✓ ᴛʀᴜᴇ" if client.protect else "✗ ꜰᴀʟsᴇ"}`
›› **ᴅɪsᴀʙʟᴇ ʙᴜᴛᴛᴏɴ:** `{"✓ ᴛʀᴜᴇ" if client.disable_btn else "✗ ꜰᴀʟsᴇ"}`
›› **ʀᴇᴘʟʏ ᴛᴇxᴛ:** `{"✓ sᴇᴛ" if client.reply_text else "✗ ɴᴏᴛ sᴇᴛ"}`
›› **ᴀᴅᴍɪɴs:** `{len(client.admins)}`
›› **sʜᴏʀᴛɴᴇʀ ᴜʀʟ:** `{getattr(client, 'short_url', 'ɴᴏᴛ sᴇᴛ')}`
›› **ᴛᴜᴛᴏʀɪᴀʟ ʟɪɴᴋ:** `{getattr(client, 'tutorial_link', 'ɴᴏᴛ sᴇᴛ')}`
›› **sᴛᴀʀᴛ ᴍᴇssᴀɢᴇ:** `{"✓ sᴇᴛ" if client.messages.get('START') else "✗ ɴᴏᴛ sᴇᴛ"}`
›› **sᴛᴀʀᴛ ɪᴍᴀɢᴇ:** `{bool(client.messages.get('START_PHOTO', ''))}`
›› **ꜰꜱᴜʙ ᴍᴇssᴀɢᴇ:** `{"✓ sᴇᴛ" if client.messages.get('FSUB') else "✗ ɴᴏᴛ sᴇᴛ"}`
›› **ꜰꜱᴜʙ ɪᴍᴀɢᴇ:** `{bool(client.messages.get('FSUB_PHOTO', ''))}`
›› **ᴀʙᴏᴜᴛ ᴍᴇssᴀɢᴇ:** `{"✓ sᴇᴛ" if client.messages.get('ABOUT') else "✗ ɴᴏᴛ sᴇᴛ"}`
›› **ʀᴇᴘʟʏ ᴍᴇssᴀɢᴇ:** `{"✓ sᴇᴛ" if client.reply_text else "✗ ɴᴏᴛ sᴇᴛ"}`"""

    reply_markup = InlineKeyboardMarkup([
        [InlineKeyboardButton('ꜰꜱᴜʙ ᴄʜᴀɴɴᴇʟꜱ', 'fsub'), InlineKeyboardButton('ᴅʙ ᴄʜᴀɴɴᴇʟꜱ', 'db_channels')],
        [InlineKeyboardButton('ᴀᴅᴍɪɴꜱ', 'admins'), InlineKeyboardButton('ᴀᴜᴛᴏ ᴅᴇʟᴇᴛᴇ', 'auto_del')],
        [InlineKeyboardButton('ʜᴏᴍᴇ', 'home'), InlineKeyboardButton('›› ɴᴇxᴛ', 'settings_page_2')]
    ])
    await query.message.edit_text(msg, reply_markup=reply_markup)
    return

#===============================================================#

@Client.on_callback_query(filters.regex("^settings_page_2$"))
async def settings_page_2(client, query):
    total_fsub = len(client.fsub_dict)
    request_enabled = sum(1 for data in client.fsub_dict.values() if data[2])
    timer_enabled = sum(1 for data in client.fsub_dict.values() if data[3] > 0)
    total_db_channels = len(getattr(client, 'db_channels', {}))
    primary_db = getattr(client, 'primary_db_channel', client.db)

    msg = f"""<blockquote>✦ sᴇᴛᴛɪɴɢs ᴏғ @{client.username}</blockquote>
›› **ꜰꜱᴜʙ ᴄʜᴀɴɴᴇʟs:** `{total_fsub}` (ʀᴇǫᴜᴇsᴛ: {request_enabled}, ᴛɪᴍᴇʀ: {timer_enabled})
›› **ᴅʙ ᴄʜᴀɴɴᴇʟs:** `{total_db_channels}` (ᴘʀɪᴍᴀʀʏ: `{primary_db}`)
›› **ᴀᴜᴛᴏ ᴅᴇʟᴇᴛᴇ ᴛɪᴍᴇʀ:** `{client.auto_del}`
›› **ᴘʀᴏᴛᴇᴄᴛ ᴄᴏɴᴛᴇɴᴛ:** `{"✓ ᴛʀᴜᴇ" if client.protect else "✗ ꜰᴀʟsᴇ"}`
›› **ᴅɪsᴀʙʟᴇ ʙᴜᴛᴛᴏɴ:** `{"✓ ᴛʀᴜᴇ" if client.disable_btn else "✗ ꜰᴀʟsᴇ"}`
›› **ʀᴇᴘʟʏ ᴛᴇxᴛ:** `{"✓ sᴇᴛ" if client.reply_text else "✗ ɴᴏᴛ sᴇᴛ"}`
›› **ᴀᴅᴍɪɴs:** `{len(client.admins)}`
›› **sʜᴏʀᴛɴᴇʀ ᴜʀʟ:** `{getattr(client, 'short_url', 'ɴᴏᴛ sᴇᴛ')}`
›› **ᴛᴜᴛᴏʀɪᴀʟ ʟɪɴᴋ:** `{getattr(client, 'tutorial_link', 'ɴᴏᴛ sᴇᴛ')}`
›› **sᴛᴀʀᴛ ᴍᴇssᴀɢᴇ:** `{"✓ sᴇᴛ" if client.messages.get('START') else "✗ ɴᴏᴛ sᴇᴛ"}`
›› **sᴛᴀʀᴛ ɪᴍᴀɢᴇ:** `{bool(client.messages.get('START_PHOTO', ''))}`
›› **ꜰꜱᴜʙ ᴍᴇssᴀɢᴇ:** `{"✓ sᴇᴛ" if client.messages.get('FSUB') else "✗ ɴᴏᴛ sᴇᴛ"}`
›› **ꜰꜱᴜʙ ɪᴍᴀɢᴇ:** `{bool(client.messages.get('FSUB_PHOTO', ''))}`
›› **ᴀʙᴏᴜᴛ ᴍᴇssᴀɢᴇ:** `{"✓ sᴇᴛ" if client.messages.get('ABOUT') else "✗ ɴᴏᴛ sᴇᴛ"}`
›› **ʀᴇᴘʟʏ ᴍᴇssᴀɢᴇ:** `{"✓ sᴇᴛ" if client.reply_text else "✗ ɴᴏᴛ sᴇᴛ"}`"""

    reply_markup = InlineKeyboardMarkup([
        [InlineKeyboardButton('ᴘʀᴏᴛᴇᴄᴛ ᴄᴏɴᴛᴇɴᴛ', 'protect'), InlineKeyboardButton('ᴘʜᴏᴛᴏs', 'photos')],
        [InlineKeyboardButton('ᴛᴇxᴛs', 'texts'), InlineKeyboardButton('sʜᴏʀᴛɴᴇʀ', 'shortner')],
        [InlineKeyboardButton('📤 ᴘᴏsᴛ ᴍᴀɴᴀɢᴇʀ', 'pm_main'), InlineKeyboardButton('ᴜsᴇʀs', 'users_panel')],
        [InlineKeyboardButton('‹ ᴘʀᴇᴠ', 'settings'), InlineKeyboardButton('ʜᴏᴍᴇ', 'home')]
    ])
    await query.message.edit_text(msg, reply_markup=reply_markup)
    return

#===============================================================#

@Client.on_callback_query(filters.regex("^fsub$"))
async def fsub(client, query):
    if client.fsub_dict:
        channel_list = []
        for channel_id, channel_data in client.fsub_dict.items():
            channel_name = channel_data[0] if channel_data and len(channel_data) > 0 else "Unknown"
            request_status = "✓ ʀᴇǫᴜᴇsᴛ" if channel_data[2] else "✗ ʀᴇǫᴜᴇsᴛ"
            timer_status = f"ᴛɪᴍᴇʀ: {channel_data[3]}ᴍ" if channel_data[3] > 0 else "ᴛɪᴍᴇʀ: ∞"
            channel_list.append(f"• `{channel_name}` (`{channel_id}`) - {request_status}, {timer_status}")
        channels_display = "\n".join(channel_list)
    else:
        channels_display = "_ɴᴏ ꜰᴏʀᴄᴇ sᴜʙsᴄʀɪᴘᴛɪᴏɴ ᴄʜᴀɴɴᴇʟs ᴄᴏɴғɪɢᴜʀᴇᴅ_"

    msg = f"""<blockquote>✦ ꜰᴏʀᴄᴇ sᴜʙsᴄʀɪᴘᴛɪᴏɴ sᴇᴛᴛɪɴɢs</blockquote>
›› **ᴄᴏɴғɪɢᴜʀᴇᴅ ᴄʜᴀɴɴᴇʟs:**
{channels_display}

__ᴜsᴇ ᴛʜᴇ ᴀᴘᴘʀᴏᴘʀɪᴀᴛᴇ ʙᴜᴛᴛᴏɴ ʙᴇʟᴏᴡ ᴛᴏ ᴀᴅᴅ ᴏʀ ʀᴇᴍᴏᴠᴇ ᴀ ꜰᴏʀᴄᴇ sᴜʙsᴄʀɪᴘᴛɪᴏɴ ᴄʜᴀɴɴᴇʟ ʙᴀsᴇᴅ ᴏɴ ʏᴏᴜʀ ɴᴇᴇᴅs!__
"""
    reply_markup = InlineKeyboardMarkup([
        [InlineKeyboardButton('›› ᴀᴅᴅ ᴄʜᴀɴɴᴇʟ', 'add_fsub'), InlineKeyboardButton('›› ʀᴇᴍᴏᴠᴇ ᴄʜᴀɴɴᴇʟ', 'rm_fsub')],
        [InlineKeyboardButton('‹ ʙᴀᴄᴋ', 'settings')]]
    )
    await query.message.edit_text(msg, reply_markup=reply_markup)
    return

#===============================================================#

@Client.on_callback_query(filters.regex("^db_channels$"))
async def db_channels(client, query):
    if not query.from_user.id in client.admins:
        return await query.answer('✗ ᴏɴʟʏ ᴀᴅᴍɪɴs ᴄᴀɴ ᴜsᴇ ᴛʜɪs!', show_alert=True)

    db_chs = getattr(client, 'db_channels', {})
    if db_chs:
        channel_list = []
        for channel_id_str, channel_data in db_chs.items():
            channel_name = channel_data.get('name', 'Unknown')
            is_primary = "✓ ᴘʀɪᴍᴀʀʏ" if channel_data.get('is_primary', False) else "• sᴇᴄᴏɴᴅᴀʀʏ"
            is_active = "✓ ᴀᴄᴛɪᴠᴇ" if channel_data.get('is_active', True) else "✗ ɪɴᴀᴄᴛɪᴠᴇ"
            channel_list.append(f"• `{channel_name}` (`{channel_id_str}`)\n  {is_primary} | {is_active}")
        channels_display = "\n\n".join(channel_list)
    else:
        channels_display = "_ɴᴏ ᴅᴀᴛᴀʙᴀsᴇ ᴄʜᴀɴɴᴇʟs ᴄᴏɴғɪɢᴜʀᴇᴅ_"

    primary_db = getattr(client, 'primary_db_channel', client.db)

    msg = f"""<blockquote>✦ ᴅᴀᴛᴀʙᴀsᴇ ᴄʜᴀɴɴᴇʟs sᴇᴛᴛɪɴɢs</blockquote>
›› **ᴄᴜʀʀᴇɴᴛ ᴘʀɪᴍᴀʀʏ ᴅʙ:** `{primary_db}`
›› **ᴛᴏᴛᴀʟ ᴅʙ ᴄʜᴀɴɴᴇʟs:** `{len(db_chs)}`

**ᴄᴏɴғɪɢᴜʀᴇᴅ ᴄʜᴀɴɴᴇʟs:**
{channels_display}

__ᴜsᴇ ᴛʜᴇ ᴀᴘᴘʀᴏᴘʀɪᴀᴛᴇ ʙᴜᴛᴛᴏɴ ʙᴇʟᴏᴡ ᴛᴏ ᴍᴀɴᴀɢᴇ ʏᴏᴜʀ ᴅᴀᴛᴀʙᴀsᴇ ᴄʜᴀɴɴᴇʟs!__
"""
    reply_markup = InlineKeyboardMarkup([
        [InlineKeyboardButton('›› ᴀᴅᴅ ᴅʙ ᴄʜᴀɴɴᴇʟ', 'add_db_channel'), InlineKeyboardButton('›› ʀᴇᴍᴏᴠᴇ ᴅʙ ᴄʜᴀɴɴᴇʟ', 'rm_db_channel')],
        [InlineKeyboardButton('›› sᴇᴛ ᴘʀɪᴍᴀʀʏ', 'set_primary_db'), InlineKeyboardButton('›› sᴛᴀᴛᴜs', 'toggle_db_status')],
        [InlineKeyboardButton('‹ ʙᴀᴄᴋ', 'settings')]
    ])
    await query.message.edit_text(msg, reply_markup=reply_markup)
    return

#===============================================================#

@Client.on_callback_query(filters.regex("^add_db_channel$"))
async def add_db_channel(client, query):
    if not query.from_user.id in client.admins:
        return await query.answer('✗ ᴏɴʟʏ ᴀᴅᴍɪɴs ᴄᴀɴ ᴜsᴇ ᴛʜɪs!', show_alert=True)

    await query.answer()
    msg = f"""<blockquote>✦ ᴀᴅᴅ ɴᴇᴡ ᴅᴀᴛᴀʙᴀsᴇ ᴄʜᴀɴɴᴇʟ</blockquote>
›› **ᴄᴜʀʀᴇɴᴛ ᴅʙ ᴄʜᴀɴɴᴇʟs:** `{len(getattr(client, 'db_channels', {}))}`

__sᴇɴᴅ ᴛʜᴇ ᴄʜᴀɴɴᴇʟ ɪᴅ (ɴᴇɢᴀᴛɪᴠᴇ ɪɴᴛᴇɢᴇʀ ᴠᴀʟᴜᴇ) ᴏғ ᴛʜᴇ ᴅᴀᴛᴀʙᴀsᴇ ᴄʜᴀɴɴᴇʟ ʏᴏᴜ ᴡᴀɴᴛ ᴛᴏ ᴀᴅᴅ ɪɴ ᴛʜᴇ ɴᴇxᴛ 60 sᴇᴄᴏɴᴅs!__

**ᴇxᴀᴍᴘʟᴇ:** `-1001234567675`
**ɴᴏᴛᴇ:** ᴍᴀᴋᴇ sᴜʀᴇ ᴛʜᴇ ʙᴏᴛ ɪs ᴀᴅᴍɪɴ ɪɴ ᴛʜᴇ ᴄʜᴀɴɴᴇʟ!"""

    await query.message.edit_text(msg)
    try:
        res = await client.listen(user_id=query.from_user.id, filters=filters.text, timeout=60)
        channel_id_text = res.text.strip()

        if not channel_id_text.lstrip('-').isdigit():
            return await query.message.edit_text("**✗ ɪɴᴠᴀʟɪᴅ ᴄʜᴀɴɴᴇʟ ɪᴅ!**",
                reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton('‹ ʙᴀᴄᴋ', 'db_channels')]]))

        channel_id = int(channel_id_text)
        db_chs = getattr(client, 'db_channels', {})

        if str(channel_id) in db_chs:
            return await query.message.edit_text(f"**✗ ᴄʜᴀɴɴᴇʟ `{channel_id}` ɪs ᴀʟʀᴇᴀᴅʏ ᴀᴅᴅᴇᴅ!**",
                reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton('‹ ʙᴀᴄᴋ', 'db_channels')]]))

        try:
            chat = await client.get_chat(channel_id)
            test_msg = await client.send_message(chat_id=channel_id, text="ᴛᴇsᴛɪɴɢ ᴅʙ ᴄʜᴀɴɴᴇʟ ᴀᴄᴄᴇss...")
            await test_msg.delete()

            channel_data = {
                'name': chat.title,
                'is_primary': len(db_chs) == 0,
                'is_active': True,
                'added_by': query.from_user.id
            }

            await client.mongodb.add_db_channel(channel_id, channel_data)

            if not hasattr(client, 'db_channels'):
                client.db_channels = {}
            client.db_channels[str(channel_id)] = channel_data

            if channel_data['is_primary']:
                client.primary_db_channel = channel_id
                await client.mongodb.set_primary_db_channel(channel_id)

            await query.message.edit_text(f"""**✓ ᴅᴀᴛᴀʙᴀsᴇ ᴄʜᴀɴɴᴇʟ ᴀᴅᴅᴇᴅ!**

›› **ᴄʜᴀɴɴᴇʟ:** `{chat.title}`
›› **ɪᴅ:** `{channel_id}`
›› **sᴛᴀᴛᴜs:** {'ᴘʀɪᴍᴀʀʏ' if channel_data['is_primary'] else 'sᴇᴄᴏɴᴅᴀʀʏ'}""",
                reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton('‹ ʙᴀᴄᴋ', 'db_channels')]]))

        except Exception as e:
            await query.message.edit_text(f"**✗ ᴇʀʀᴏʀ:** `{str(e)}`\n\n__ᴍᴀᴋᴇ sᴜʀᴇ ʙᴏᴛ ɪs ᴀᴅᴍɪɴ ɪɴ ᴛʜᴇ ᴄʜᴀɴɴᴇʟ!__",
                reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton('‹ ʙᴀᴄᴋ', 'db_channels')]]))

    except ListenerTimeout:
        await query.message.edit_text("**✗ ᴛɪᴍᴇᴏᴜᴛ!**",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton('‹ ʙᴀᴄᴋ', 'db_channels')]]))
    except Exception as e:
        await query.message.edit_text(f"**✗ ᴇʀʀᴏʀ:** `{str(e)}`",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton('‹ ʙᴀᴄᴋ', 'db_channels')]]))

#===============================================================#

@Client.on_callback_query(filters.regex("^rm_db_channel$"))
async def rm_db_channel(client, query):
    if not query.from_user.id in client.admins:
        return await query.answer('✗ ᴏɴʟʏ ᴀᴅᴍɪɴs ᴄᴀɴ ᴜsᴇ ᴛʜɪs!', show_alert=True)

    await query.answer()
    db_chs = getattr(client, 'db_channels', {})

    if not db_chs:
        return await query.message.edit_text("**✗ ɴᴏ ᴅᴀᴛᴀʙᴀsᴇ ᴄʜᴀɴɴᴇʟs ᴛᴏ ʀᴇᴍᴏᴠᴇ!**",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton('‹ ʙᴀᴄᴋ', 'db_channels')]]))

    lines = ""
    for channel_id_str, channel_data in db_chs.items():
        channel_name = channel_data.get('name', 'Unknown')
        is_primary = " (ᴘʀɪᴍᴀʀʏ)" if channel_data.get('is_primary', False) else ""
        lines += f"• `{channel_name}` - `{channel_id_str}`{is_primary}\n"

    await query.message.edit_text(f"<blockquote>✦ ʀᴇᴍᴏᴠᴇ ᴅʙ ᴄʜᴀɴɴᴇʟ</blockquote>\n\n{lines}\n__sᴇɴᴅ ᴄʜᴀɴɴᴇʟ ɪᴅ ᴛᴏ ʀᴇᴍᴏᴠᴇ (60s):__")
    try:
        res = await client.listen(user_id=query.from_user.id, filters=filters.text, timeout=60)
        channel_id_text = res.text.strip()

        if not channel_id_text.lstrip('-').isdigit():
            return await query.message.edit_text("**✗ ɪɴᴠᴀʟɪᴅ ɪᴅ!**",
                reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton('‹ ʙᴀᴄᴋ', 'db_channels')]]))

        channel_id = int(channel_id_text)

        if str(channel_id) not in db_chs:
            return await query.message.edit_text(f"**✗ ᴄʜᴀɴɴᴇʟ `{channel_id}` ɴᴏᴛ ꜰᴏᴜɴᴅ!**",
                reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton('‹ ʙᴀᴄᴋ', 'db_channels')]]))

        if db_chs[str(channel_id)].get('is_primary', False) and len(db_chs) > 1:
            return await query.message.edit_text("**✗ ᴄᴀɴɴᴏᴛ ʀᴇᴍᴏᴠᴇ ᴘʀɪᴍᴀʀʏ ᴄʜᴀɴɴᴇʟ!**\n__sᴇᴛ ᴀɴᴏᴛʜᴇʀ ᴀs ᴘʀɪᴍᴀʀʏ ꜰɪʀsᴛ.__",
                reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton('‹ ʙᴀᴄᴋ', 'db_channels')]]))

        channel_name = db_chs[str(channel_id)].get('name', 'Unknown')
        await client.mongodb.remove_db_channel(channel_id)
        del client.db_channels[str(channel_id)]

        await query.message.edit_text(f"**✓ ʀᴇᴍᴏᴠᴇᴅ:** `{channel_name}` (`{channel_id}`)",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton('‹ ʙᴀᴄᴋ', 'db_channels')]]))

    except ListenerTimeout:
        await query.message.edit_text("**✗ ᴛɪᴍᴇᴏᴜᴛ!**",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton('‹ ʙᴀᴄᴋ', 'db_channels')]]))
    except Exception as e:
        await query.message.edit_text(f"**✗ ᴇʀʀᴏʀ:** `{str(e)}`",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton('‹ ʙᴀᴄᴋ', 'db_channels')]]))

#===============================================================#

@Client.on_callback_query(filters.regex("^set_primary_db$"))
async def set_primary_db(client, query):
    if not query.from_user.id in client.admins:
        return await query.answer('✗ ᴏɴʟʏ ᴀᴅᴍɪɴs ᴄᴀɴ ᴜsᴇ ᴛʜɪs!', show_alert=True)

    await query.answer()
    db_chs = getattr(client, 'db_channels', {})

    if not db_chs:
        return await query.message.edit_text("**✗ ɴᴏ ᴄʜᴀɴɴᴇʟs ᴀᴠᴀɪʟᴀʙʟᴇ!**",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton('‹ ʙᴀᴄᴋ', 'db_channels')]]))

    lines = ""
    for channel_id_str, channel_data in db_chs.items():
        channel_name = channel_data.get('name', 'Unknown')
        is_primary = " (ᴄᴜʀʀᴇɴᴛ)" if channel_data.get('is_primary', False) else ""
        lines += f"• `{channel_name}` - `{channel_id_str}`{is_primary}\n"

    await query.message.edit_text(f"<blockquote>✦ sᴇᴛ ᴘʀɪᴍᴀʀʏ ᴅʙ</blockquote>\n\n{lines}\n__sᴇɴᴅ ᴄʜᴀɴɴᴇʟ ɪᴅ (60s):__")
    try:
        res = await client.listen(user_id=query.from_user.id, filters=filters.text, timeout=60)
        channel_id_text = res.text.strip()

        if not channel_id_text.lstrip('-').isdigit():
            return await query.message.edit_text("**✗ ɪɴᴠᴀʟɪᴅ ɪᴅ!**",
                reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton('‹ ʙᴀᴄᴋ', 'db_channels')]]))

        channel_id = int(channel_id_text)

        if str(channel_id) not in db_chs:
            return await query.message.edit_text(f"**✗ ᴄʜᴀɴɴᴇʟ `{channel_id}` ɴᴏᴛ ꜰᴏᴜɴᴅ!**",
                reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton('‹ ʙᴀᴄᴋ', 'db_channels')]]))

        await client.mongodb.set_primary_db_channel(channel_id)
        for ch_id, ch_data in client.db_channels.items():
            ch_data['is_primary'] = (int(ch_id) == channel_id)
        client.primary_db_channel = channel_id
        client.db = channel_id

        channel_name = db_chs[str(channel_id)].get('name', 'Unknown')
        await query.message.edit_text(f"**✓ ᴘʀɪᴍᴀʀʏ ᴜᴘᴅᴀᴛᴇᴅ!**\n\n**ɴᴇᴡ ᴘʀɪᴍᴀʀʏ:** `{channel_name}` (`{channel_id}`)",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton('‹ ʙᴀᴄᴋ', 'db_channels')]]))

    except ListenerTimeout:
        await query.message.edit_text("**✗ ᴛɪᴍᴇᴏᴜᴛ!**",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton('‹ ʙᴀᴄᴋ', 'db_channels')]]))
    except Exception as e:
        await query.message.edit_text(f"**✗ ᴇʀʀᴏʀ:** `{str(e)}`",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton('‹ ʙᴀᴄᴋ', 'db_channels')]]))

#===============================================================#

@Client.on_callback_query(filters.regex("^toggle_db_status$"))
async def toggle_db_status(client, query):
    if not query.from_user.id in client.admins:
        return await query.answer('✗ ᴏɴʟʏ ᴀᴅᴍɪɴs ᴄᴀɴ ᴜsᴇ ᴛʜɪs!', show_alert=True)

    await query.answer()
    db_chs = getattr(client, 'db_channels', {})

    if not db_chs:
        return await query.message.edit_text("**✗ ɴᴏ ᴄʜᴀɴɴᴇʟs ᴀᴠᴀɪʟᴀʙʟᴇ!**",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton('‹ ʙᴀᴄᴋ', 'db_channels')]]))

    lines = ""
    for channel_id_str, channel_data in db_chs.items():
        channel_name = channel_data.get('name', 'Unknown')
        status = "🟢 ᴀᴄᴛɪᴠᴇ" if channel_data.get('is_active', True) else "🔴 ɪɴᴀᴄᴛɪᴠᴇ"
        lines += f"• `{channel_name}` - `{channel_id_str}` ({status})\n"

    await query.message.edit_text(f"<blockquote>✦ ᴛᴏɢɢʟᴇ ᴄʜᴀɴɴᴇʟ sᴛᴀᴛᴜs</blockquote>\n\n{lines}\n__sᴇɴᴅ ᴄʜᴀɴɴᴇʟ ɪᴅ (60s):__")
    try:
        res = await client.listen(user_id=query.from_user.id, filters=filters.text, timeout=60)
        channel_id_text = res.text.strip()

        if not channel_id_text.lstrip('-').isdigit():
            return await query.message.edit_text("**✗ ɪɴᴠᴀʟɪᴅ ɪᴅ!**",
                reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton('‹ ʙᴀᴄᴋ', 'db_channels')]]))

        channel_id = int(channel_id_text)

        if str(channel_id) not in db_chs:
            return await query.message.edit_text(f"**✗ ᴄʜᴀɴɴᴇʟ `{channel_id}` ɴᴏᴛ ꜰᴏᴜɴᴅ!**",
                reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton('‹ ʙᴀᴄᴋ', 'db_channels')]]))

        new_status = await client.mongodb.toggle_db_channel_status(channel_id)
        if new_status is not None:
            client.db_channels[str(channel_id)]['is_active'] = new_status
            channel_name = db_chs[str(channel_id)].get('name', 'Unknown')
            status_text = "🟢 ᴀᴄᴛɪᴠᴇ" if new_status else "🔴 ɪɴᴀᴄᴛɪᴠᴇ"
            await query.message.edit_text(f"**✓ sᴛᴀᴛᴜs ᴜᴘᴅᴀᴛᴇᴅ!**\n\n`{channel_name}` → {status_text}",
                reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton('‹ ʙᴀᴄᴋ', 'db_channels')]]))
        else:
            await query.message.edit_text("**✗ ꜰᴀɪʟᴇᴅ ᴛᴏ ᴛᴏɢɢʟᴇ!**",
                reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton('‹ ʙᴀᴄᴋ', 'db_channels')]]))

    except ListenerTimeout:
        await query.message.edit_text("**✗ ᴛɪᴍᴇᴏᴜᴛ!**",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton('‹ ʙᴀᴄᴋ', 'db_channels')]]))
    except Exception as e:
        await query.message.edit_text(f"**✗ ᴇʀʀᴏʀ:** `{str(e)}`",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton('‹ ʙᴀᴄᴋ', 'db_channels')]]))

#===============================================================#

@Client.on_callback_query(filters.regex("^admins$"))
async def admins(client, query):
    if not (query.from_user.id == OWNER_ID):
        return await query.answer('This can only be used by owner.')
    msg = f"""<blockquote>✦ ᴀᴅᴍɪɴ sᴇᴛᴛɪɴɢs</blockquote>
**ᴀᴅᴍɪɴ ɪᴅs:** {", ".join(f"`{a}`" for a in client.admins)}

__ᴜsᴇ ᴛʜᴇ ʙᴜᴛᴛᴏɴs ʙᴇʟᴏᴡ ᴛᴏ ᴀᴅᴅ ᴏʀ ʀᴇᴍᴏᴠᴇ ᴀᴅᴍɪɴs!__
"""
    reply_markup = InlineKeyboardMarkup([
        [InlineKeyboardButton('ᴀᴅᴅ ᴀᴅᴍɪɴ', 'add_admin'), InlineKeyboardButton('ʀᴇᴍᴏᴠᴇ ᴀᴅᴍɪɴ', 'rm_admin')],
        [InlineKeyboardButton('‹ ʙᴀᴄᴋ', 'settings')]]
    )
    await query.message.edit_text(msg, reply_markup=reply_markup)
    return

#===============================================================#

@Client.on_callback_query(filters.regex("^photos$"))
async def photos(client, query):
    try:
        start_pool_count = len(await client.mongodb.get_random_photos("START"))
        fsub_pool_count = len(await client.mongodb.get_random_photos("FSUB"))
        home_pool_count = len(await client.mongodb.get_random_photos("HOME"))
        about_pool_count = len(await client.mongodb.get_random_photos("ABOUT"))
        wait_timer_pool_count = len(await client.mongodb.get_random_photos("WAIT_TIMER"))
        delivery_pool_count = len(await client.mongodb.get_random_photos("DELIVERY"))
        locked_pool_count = len(await client.mongodb.get_random_photos("LOCKED"))
    except Exception:
        start_pool_count = fsub_pool_count = home_pool_count = about_pool_count = wait_timer_pool_count = delivery_pool_count = locked_pool_count = 0

    msg = f"""<blockquote>✦ ᴘʜᴏᴛᴏs sᴇᴛᴛɪɴɢs</blockquote>
›› **sᴛᴀʀᴛ ᴘʜᴏᴛᴏ:** `{"✓ sᴇᴛ" if client.messages.get("START_PHOTO") else "✗ ɴᴏᴛ sᴇᴛ"}`
›› **ꜰꜱᴜʙ ᴘʜᴏᴛᴏ:** `{"✓ sᴇᴛ" if client.messages.get("FSUB_PHOTO") else "✗ ɴᴏᴛ sᴇᴛ"}`

**ʀᴀɴᴅᴏᴍ ᴘʜᴏᴛᴏs ᴘᴏᴏʟ:**
›› sᴛᴀʀᴛ: `{start_pool_count}` | ꜰꜱᴜʙ: `{fsub_pool_count}` | ʜᴏᴍᴇ: `{home_pool_count}` | ᴀʙᴏᴜᴛ: `{about_pool_count}` | ᴡᴀɪᴛ: `{wait_timer_pool_count}` | ᴅᴇʟɪᴠᴇʀʏ: `{delivery_pool_count}` | ʟᴏᴄᴋᴇᴅ: `{locked_pool_count}`

__sɪɴɢʟᴇ ᴘʜᴏᴛᴏ ɪs ᴜsᴇᴅ ᴀs ꜰᴀʟʟʙᴀᴄᴋ ᴡʜᴇɴ ʀᴀɴᴅᴏᴍ ᴘᴏᴏʟ ɪs ᴇᴍᴘᴛʏ.__
"""
    reply_markup = InlineKeyboardMarkup([
        [
            InlineKeyboardButton(
                ('ꜱᴇᴛ' if not client.messages.get("START_PHOTO") else 'ᴄʜᴀɴɢᴇ') + ' sᴛᴀʀᴛ ᴘʜᴏᴛᴏ',
                callback_data='add_start_photo'
            ),
            InlineKeyboardButton(
                ('ꜱᴇᴛ' if not client.messages.get("FSUB_PHOTO") else 'ᴄʜᴀɴɢᴇ') + ' ꜰꜱᴜʙ ᴘʜᴏᴛᴏ',
                callback_data='add_fsub_photo'
            )
        ],
        [
            InlineKeyboardButton('ʀᴇᴍᴏᴠᴇ sᴛᴀʀᴛ ᴘʜᴏᴛᴏ', callback_data='rm_start_photo'),
            InlineKeyboardButton('ʀᴇᴍᴏᴠᴇ ꜰꜱᴜʙ ᴘʜᴏᴛᴏ', callback_data='rm_fsub_photo')
        ],
        [InlineKeyboardButton('🎲 ʀᴀɴᴅᴏᴍ ᴘʜᴏᴛᴏs ᴘᴏᴏʟ', callback_data='random_photos_menu')],
        [InlineKeyboardButton('‹ ʙᴀᴄᴋ', callback_data='settings')]
    ])
    await query.message.edit_text(msg, reply_markup=reply_markup)
    return

#===============================================================#

@Client.on_callback_query(filters.regex("^random_photos_menu$"))
async def random_photos_menu(client, query):
    if not query.from_user.id in client.admins:
        return await query.answer('✗ ᴏɴʟʏ ᴀᴅᴍɪɴs ᴄᴀɴ ᴜsᴇ ᴛʜɪs!', show_alert=True)
    await query.answer()

    try:
        start_count = len(await client.mongodb.get_random_photos("START"))
        fsub_count = len(await client.mongodb.get_random_photos("FSUB"))
        home_count = len(await client.mongodb.get_random_photos("HOME"))
        about_count = len(await client.mongodb.get_random_photos("ABOUT"))
        wait_timer_count = len(await client.mongodb.get_random_photos("WAIT_TIMER"))
        delivery_count = len(await client.mongodb.get_random_photos("DELIVERY"))
        locked_count = len(await client.mongodb.get_random_photos("LOCKED"))
    except Exception:
        start_count = fsub_count = home_count = about_count = wait_timer_count = delivery_count = locked_count = 0

    msg = f"""<blockquote>🎲 ʀᴀɴᴅᴏᴍ ᴘʜᴏᴛᴏs ᴘᴏᴏʟ</blockquote>

›› **sᴛᴀʀᴛ:** `{start_count}` | **ꜰꜱᴜʙ:** `{fsub_count}` | **ʜᴏᴍᴇ:** `{home_count}` | **ᴀʙᴏᴜᴛ:** `{about_count}` | **ᴡᴀɪᴛ:** `{wait_timer_count}` | **ᴅᴇʟɪᴠᴇʀʏ:** `{delivery_count}` | **ʟᴏᴄᴋᴇᴅ:** `{locked_count}`

__sᴇʟᴇᴄᴛ ᴘᴏᴏʟ ᴛᴏ ᴍᴀɴᴀɢᴇ:__
"""
    reply_markup = InlineKeyboardMarkup([
        [
            InlineKeyboardButton(f'sᴛᴀʀᴛ ({start_count})', callback_data='rp_manage_START'),
            InlineKeyboardButton(f'ꜰꜱᴜʙ ({fsub_count})', callback_data='rp_manage_FSUB'),
        ],
        [
            InlineKeyboardButton(f'ʜᴏᴍᴇ ({home_count})', callback_data='rp_manage_HOME'),
            InlineKeyboardButton(f'ᴀʙᴏᴜᴛ ({about_count})', callback_data='rp_manage_ABOUT'),
        ],
        [
            InlineKeyboardButton(f'ᴡᴀɪᴛ ᴛɪᴍᴇʀ ({wait_timer_count})', callback_data='rp_manage_WAIT_TIMER'),
            InlineKeyboardButton(f'ᴅᴇʟɪᴠᴇʀʏ ({delivery_count})', callback_data='rp_manage_DELIVERY'),
        ],
        [
            InlineKeyboardButton(f'ʟᴏᴄᴋᴇᴅ ({locked_count})', callback_data='rp_manage_LOCKED'),
        ],
        [InlineKeyboardButton('‹ ʙᴀᴄᴋ', callback_data='photos')]
    ])
    await query.message.edit_text(msg, reply_markup=reply_markup)

#===============================================================#

@Client.on_callback_query(filters.regex(r"^rp_manage_(START|FSUB|HOME|ABOUT|WAIT_TIMER|DELIVERY|LOCKED)$"))
async def rp_manage_pool(client, query):
    if not query.from_user.id in client.admins:
        return await query.answer('✗ ᴏɴʟʏ ᴀᴅᴍɪɴs ᴄᴀɴ ᴜsᴇ ᴛʜɪs!', show_alert=True)
    await query.answer()

    photo_type = query.data.split("_", 2)[-1]  # rp_manage_WAIT_TIMER → WAIT_TIMER, rp_manage_DELIVERY → DELIVERY, rp_manage_LOCKED → LOCKED ✓

    try:
        pool = await client.mongodb.get_random_photos(photo_type)
    except Exception:
        pool = []

    pool_display = ""
    for i, pid in enumerate(pool, 1):
        short = pid[:30] + "..." if len(pid) > 30 else pid
        pool_display += f"`{i}.` `{short}`\n"
    if not pool_display:
        pool_display = "_ᴘᴏᴏʟ ɪs ᴇᴍᴘᴛʏ_"

    msg = f"""<blockquote>🎲 {photo_type} ᴘᴏᴏʟ</blockquote>

›› **ᴛᴏᴛᴀʟ:** `{len(pool)}`

{pool_display}"""
    reply_markup = InlineKeyboardMarkup([
        [
            InlineKeyboardButton('➕ ᴀᴅᴅ', callback_data=f'rp_add_{photo_type}'),
            InlineKeyboardButton('➖ ʀᴇᴍᴏᴠᴇ', callback_data=f'rp_rm_{photo_type}'),
        ],
        [InlineKeyboardButton('🗑 ᴄʟᴇᴀʀ ᴀʟʟ', callback_data=f'rp_clear_{photo_type}')],
        [InlineKeyboardButton('‹ ʙᴀᴄᴋ', callback_data='random_photos_menu')]
    ])
    await query.message.edit_text(msg, reply_markup=reply_markup)

#===============================================================#

@Client.on_callback_query(filters.regex(r"^rp_add_(START|FSUB|HOME|ABOUT|WAIT_TIMER|DELIVERY|LOCKED)$"))
async def rp_add_photo(client, query):
    if not query.from_user.id in client.admins:
        return await query.answer('✗ ᴏɴʟʏ ᴀᴅᴍɪɴs ᴄᴀɴ ᴜsᴇ ᴛʜɪs!', show_alert=True)
    await query.answer()

    photo_type = query.data.split("_", 2)[-1]  # rp_add_WAIT_TIMER → WAIT_TIMER, rp_add_DELIVERY → DELIVERY, rp_add_LOCKED → LOCKED ✓
    await query.message.edit_text(
        f"<blockquote>➕ ᴀᴅᴅ ᴛᴏ {photo_type} ᴘᴏᴏʟ</blockquote>\n\n__sᴇɴᴅ ᴘʜᴏᴛᴏ ᴏʀ ɪᴍᴀɢᴇ ᴜʀʟ (60s):__"
    )

    try:
        res = await client.listen(user_id=query.from_user.id, filters=(filters.text | filters.photo), timeout=60)

        if res.photo:
            file_id = res.photo.file_id
        elif res.text and (res.text.startswith("https://") or res.text.startswith("http://")):
            file_id = res.text.strip()
        else:
            return await query.message.edit_text("**✗ ɪɴᴠᴀʟɪᴅ!** sᴇɴᴅ ᴀ ᴘʜᴏᴛᴏ ᴏʀ ʜᴛᴛᴘ/ʜᴛᴛᴘs ᴜʀʟ.",
                reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton('‹ ʙᴀᴄᴋ', f'rp_manage_{photo_type}')]]))

        added = await client.mongodb.add_random_photo(photo_type, file_id)
        if added:
            await query.message.edit_text(f"**✓ ᴀᴅᴅᴇᴅ ᴛᴏ {photo_type} ᴘᴏᴏʟ!**",
                reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton('‹ ʙᴀᴄᴋ', f'rp_manage_{photo_type}')]]))
        else:
            await query.message.edit_text(f"**✗ ᴀʟʀᴇᴀᴅʏ ɪɴ {photo_type} ᴘᴏᴏʟ!**",
                reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton('‹ ʙᴀᴄᴋ', f'rp_manage_{photo_type}')]]))

    except ListenerTimeout:
        await query.message.edit_text("**✗ ᴛɪᴍᴇᴏᴜᴛ!**",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton('‹ ʙᴀᴄᴋ', f'rp_manage_{photo_type}')]]))
    except Exception as e:
        await query.message.edit_text(f"**✗ ᴇʀʀᴏʀ:** `{e}`",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton('‹ ʙᴀᴄᴋ', f'rp_manage_{photo_type}')]]))

#===============================================================#

@Client.on_callback_query(filters.regex(r"^rp_rm_(START|FSUB|HOME|ABOUT|WAIT_TIMER|DELIVERY|LOCKED)$"))
async def rp_rm_photo(client, query):
    if not query.from_user.id in client.admins:
        return await query.answer('✗ ᴏɴʟʏ ᴀᴅᴍɪɴs ᴄᴀɴ ᴜsᴇ ᴛʜɪs!', show_alert=True)
    await query.answer()

    photo_type = query.data.split("_", 2)[-1]  # rp_rm_WAIT_TIMER → WAIT_TIMER, rp_rm_DELIVERY → DELIVERY, rp_rm_LOCKED → LOCKED ✓

    try:
        pool = await client.mongodb.get_random_photos(photo_type)
    except Exception:
        pool = []

    if not pool:
        return await query.message.edit_text(f"**✗ {photo_type} ᴘᴏᴏʟ ɪs ᴇᴍᴘᴛʏ!**",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton('‹ ʙᴀᴄᴋ', f'rp_manage_{photo_type}')]]))

    pool_display = ""
    for i, pid in enumerate(pool, 1):
        short = pid[:30] + "..." if len(pid) > 30 else pid
        pool_display += f"`{i}.` `{short}`\n"

    await query.message.edit_text(
        f"<blockquote>➖ ʀᴇᴍᴏᴠᴇ ꜰʀᴏᴍ {photo_type} ᴘᴏᴏʟ</blockquote>\n\n{pool_display}\n__sᴇɴᴅ ɴᴜᴍʙᴇʀ ᴛᴏ ʀᴇᴍᴏᴠᴇ (60s):__"
    )

    try:
        res = await client.listen(user_id=query.from_user.id, filters=filters.text, timeout=60)
        num_text = res.text.strip()

        if not num_text.isdigit():
            return await query.message.edit_text("**✗ sᴇɴᴅ ᴀ ᴠᴀʟɪᴅ ɴᴜᴍʙᴇʀ!**",
                reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton('‹ ʙᴀᴄᴋ', f'rp_manage_{photo_type}')]]))

        removed = await client.mongodb.remove_random_photo(photo_type, int(num_text))
        if removed:
            await query.message.edit_text(f"**✓ ᴘʜᴏᴛᴏ #{num_text} ʀᴇᴍᴏᴠᴇᴅ!**",
                reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton('‹ ʙᴀᴄᴋ', f'rp_manage_{photo_type}')]]))
        else:
            await query.message.edit_text(f"**✗ ɪɴᴠᴀʟɪᴅ ɴᴜᴍʙᴇʀ! ᴘᴏᴏʟ ʜᴀs {len(pool)} ᴘʜᴏᴛᴏs.**",
                reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton('‹ ʙᴀᴄᴋ', f'rp_manage_{photo_type}')]]))

    except ListenerTimeout:
        await query.message.edit_text("**✗ ᴛɪᴍᴇᴏᴜᴛ!**",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton('‹ ʙᴀᴄᴋ', f'rp_manage_{photo_type}')]]))
    except Exception as e:
        await query.message.edit_text(f"**✗ ᴇʀʀᴏʀ:** `{e}`",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton('‹ ʙᴀᴄᴋ', f'rp_manage_{photo_type}')]]))

#===============================================================#

@Client.on_callback_query(filters.regex(r"^rp_clear_(START|FSUB|HOME|ABOUT|WAIT_TIMER|DELIVERY|LOCKED)$"))
async def rp_clear_pool(client, query):
    if not query.from_user.id in client.admins:
        return await query.answer('✗ ᴏɴʟʏ ᴀᴅᴍɪɴs ᴄᴀɴ ᴜsᴇ ᴛʜɪs!', show_alert=True)
    await query.answer()

    photo_type = query.data.split("_", 2)[-1]  # rp_clear_WAIT_TIMER → WAIT_TIMER, rp_clear_DELIVERY → DELIVERY, rp_clear_LOCKED → LOCKED ✓

    try:
        await client.mongodb.clear_random_photos(photo_type)
        await query.message.edit_text(f"**✓ {photo_type} ᴘᴏᴏʟ ᴄʟᴇᴀʀᴇᴅ!**",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton('‹ ʙᴀᴄᴋ', f'rp_manage_{photo_type}')]]))
    except Exception as e:
        await query.message.edit_text(f"**✗ ᴇʀʀᴏʀ:** `{e}`",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton('‹ ʙᴀᴄᴋ', f'rp_manage_{photo_type}')]]))

#===============================================================#

@Client.on_callback_query(filters.regex("^protect$"))
async def protect(client, query):
    client.protect = False if client.protect else True
    try:
        await client.mongodb.update_bot_setting("protect", client.protect)
    except Exception as e:
        client.LOGGER(__name__, client.name).warning(f"Failed to persist protect setting: {e}")
    return await settings(client, query)

#===============================================================#

@Client.on_callback_query(filters.regex("^auto_del$"))
async def auto_del(client, query):
    msg = f"""<blockquote>✦ ᴀᴜᴛᴏ ᴅᴇʟᴇᴛᴇ ᴛɪᴍᴇʀ</blockquote>
›› **ᴄᴜʀʀᴇɴᴛ:** `{client.auto_del}` sᴇᴄᴏɴᴅs

__sᴇɴᴅ ɴᴇᴡ ᴠᴀʟᴜᴇ (0 = ᴅɪsᴀʙʟᴇ, -1 = ɴᴏ ᴄʜᴀɴɢᴇ) — 60s ᴛɪᴍᴇᴏᴜᴛ:__"""
    await query.answer()
    await query.message.edit_text(msg)
    try:
        res = await client.listen(user_id=query.from_user.id, filters=filters.text, timeout=60)
        timer = res.text.strip()
        if timer.lstrip('+-').isdigit():
            timer = int(timer)
            if timer >= 0:
                client.auto_del = timer
                try:
                    await client.mongodb.update_bot_setting("auto_del", timer)
                except Exception as e:
                    client.LOGGER(__name__, client.name).warning(f"Failed to persist auto_del setting: {e}")
                return await query.message.edit_text(f'**✓ ᴀᴜᴛᴏ ᴅᴇʟᴇᴛᴇ sᴇᴛ ᴛᴏ `{timer}` sᴇᴄᴏɴᴅs!**',
                    reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton('‹ ʙᴀᴄᴋ', 'settings')]]))
            else:
                return await query.message.edit_text("**ɴᴏ ᴄʜᴀɴɢᴇ ᴍᴀᴅᴇ.**",
                    reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton('‹ ʙᴀᴄᴋ', 'settings')]]))
        else:
            return await query.message.edit_text("**✗ ɪɴᴠᴀʟɪᴅ ᴠᴀʟᴜᴇ!**",
                reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton('‹ ʙᴀᴄᴋ', 'settings')]]))
    except ListenerTimeout:
        return await query.message.edit_text("**✗ ᴛɪᴍᴇᴏᴜᴛ!**",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton('‹ ʙᴀᴄᴋ', 'settings')]]))

#===============================================================#

@Client.on_callback_query(filters.regex("^texts$"))
async def texts(client, query):
    msg = f"""<blockquote>✦ ᴛᴇxᴛ ᴄᴏɴꜰɪɢᴜʀᴀᴛɪᴏɴ</blockquote>
›› **sᴛᴀʀᴛ:** `{"✓ sᴇᴛ" if client.messages.get('START') else "✗ ɴᴏᴛ sᴇᴛ"}`
›› **ꜰꜱᴜʙ:** `{"✓ sᴇᴛ" if client.messages.get('FSUB') else "✗ ɴᴏᴛ sᴇᴛ"}`
›› **ᴀʙᴏᴜᴛ:** `{"✓ sᴇᴛ" if client.messages.get('ABOUT') else "✗ ɴᴏᴛ sᴇᴛ"}`
›› **ʀᴇᴘʟʏ:** `{"✓ sᴇᴛ" if client.reply_text else "✗ ɴᴏᴛ sᴇᴛ"}`"""
    reply_markup = InlineKeyboardMarkup([
        [InlineKeyboardButton('sᴛᴀʀᴛ ᴛᴇxᴛ', 'start_txt'), InlineKeyboardButton('ꜰꜱᴜʙ ᴛᴇxᴛ', 'fsub_txt')],
        [InlineKeyboardButton('ʀᴇᴘʟʏ ᴛᴇxᴛ', 'reply_txt'), InlineKeyboardButton('ᴀʙᴏᴜᴛ ᴛᴇxᴛ', 'about_txt')],
        [InlineKeyboardButton('‹ ʙᴀᴄᴋ', 'settings')]]
    )
    await query.message.edit_text(msg, reply_markup=reply_markup)
    return

#===============================================================#

@Client.on_callback_query(filters.regex('^rm_start_photo$'))
async def rm_start_photo(client, query):
    client.messages['START_PHOTO'] = ''
    try:
        await client.mongodb.update_message_setting('START_PHOTO', '')
    except Exception as e:
        client.LOGGER(__name__, client.name).warning(f"Failed to persist START_PHOTO removal: {e}")
    await query.answer()
    await photos(client, query)

#===============================================================#

@Client.on_callback_query(filters.regex('^rm_fsub_photo$'))
async def rm_fsub_photo(client, query):
    client.messages['FSUB_PHOTO'] = ''
    try:
        await client.mongodb.update_message_setting('FSUB_PHOTO', '')
    except Exception as e:
        client.LOGGER(__name__, client.name).warning(f"Failed to persist FSUB_PHOTO removal: {e}")
    await query.answer()
    await photos(client, query)

#===============================================================#

@Client.on_callback_query(filters.regex("^add_start_photo$"))
async def add_start_photo(client, query):
    msg = f"""<blockquote>✦ ᴄʜᴀɴɢᴇ sᴛᴀʀᴛ ɪᴍᴀɢᴇ</blockquote>
›› **ᴄᴜʀʀᴇɴᴛ:** `{"✓ sᴇᴛ" if client.messages.get('START_PHOTO') else "✗ ɴᴏᴛ sᴇᴛ"}`

__sᴇɴᴅ ᴘʜᴏᴛᴏ ᴏʀ ɪᴍᴀɢᴇ ᴜʀʟ (60s):__"""
    await query.answer()
    await query.message.edit_text(msg)
    try:
        res = await client.listen(user_id=query.from_user.id, filters=(filters.text | filters.photo), timeout=60)
        if res.text and res.text.startswith(('https://', 'http://')):
            client.messages['START_PHOTO'] = res.text
            try:
                await client.mongodb.update_message_setting('START_PHOTO', res.text)
            except Exception as e:
                client.LOGGER(__name__, client.name).warning(f"Failed to persist START_PHOTO: {e}")
            return await query.message.edit_text("**✓ sᴛᴀʀᴛ ɪᴍᴀɢᴇ ʟɪɴᴋ sᴇᴛ!**",
                reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton('‹ ʙᴀᴄᴋ', 'photos')]]))
        elif res.photo:
            loc = res.photo.file_id
            client.messages['START_PHOTO'] = loc
            try:
                await client.mongodb.update_message_setting('START_PHOTO', loc)
            except Exception as e:
                client.LOGGER(__name__, client.name).warning(f"Failed to persist START_PHOTO: {e}")
            return await query.message.edit_text("**✓ sᴛᴀʀᴛ ɪᴍᴀɢᴇ sᴇᴛ!**",
                reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton('‹ ʙᴀᴄᴋ', 'photos')]]))
        else:
            return await query.message.edit_text("**✗ ɪɴᴠᴀʟɪᴅ!** ᴜʀʟ ᴍᴜsᴛ sᴛᴀʀᴛ ᴡɪᴛʜ ʜᴛᴛᴘ/ʜᴛᴛᴘs.",
                reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton('‹ ʙᴀᴄᴋ', 'photos')]]))
    except ListenerTimeout:
        return await query.message.edit_text("**✗ ᴛɪᴍᴇᴏᴜᴛ!**",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton('‹ ʙᴀᴄᴋ', 'photos')]]))

#===============================================================#

@Client.on_callback_query(filters.regex("^add_fsub_photo$"))
async def add_fsub_photo(client, query):
    msg = f"""<blockquote>✦ ᴄʜᴀɴɢᴇ ꜰꜱᴜʙ ɪᴍᴀɢᴇ</blockquote>
›› **ᴄᴜʀʀᴇɴᴛ:** `{"✓ sᴇᴛ" if client.messages.get('FSUB_PHOTO') else "✗ ɴᴏᴛ sᴇᴛ"}`

__sᴇɴᴅ ᴘʜᴏᴛᴏ ᴏʀ ɪᴍᴀɢᴇ ᴜʀʟ (60s):__"""
    await query.answer()
    await query.message.edit_text(msg)
    try:
        res = await client.listen(user_id=query.from_user.id, filters=(filters.text | filters.photo), timeout=60)
        if res.text and res.text.startswith(('https://', 'http://')):
            client.messages['FSUB_PHOTO'] = res.text
            try:
                await client.mongodb.update_message_setting('FSUB_PHOTO', res.text)
            except Exception as e:
                client.LOGGER(__name__, client.name).warning(f"Failed to persist FSUB_PHOTO: {e}")
            return await query.message.edit_text("**✓ ꜰꜱᴜʙ ɪᴍᴀɢᴇ ʟɪɴᴋ sᴇᴛ!**",
                reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton('‹ ʙᴀᴄᴋ', 'photos')]]))
        elif res.photo:
            loc = res.photo.file_id
            client.messages['FSUB_PHOTO'] = loc
            try:
                await client.mongodb.update_message_setting('FSUB_PHOTO', loc)
            except Exception as e:
                client.LOGGER(__name__, client.name).warning(f"Failed to persist FSUB_PHOTO: {e}")
            return await query.message.edit_text("**✓ ꜰꜱᴜʙ ɪᴍᴀɢᴇ sᴇᴛ!**",
                reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton('‹ ʙᴀᴄᴋ', 'photos')]]))
        else:
            return await query.message.edit_text("**✗ ɪɴᴠᴀʟɪᴅ!** ᴜʀʟ ᴍᴜsᴛ sᴛᴀʀᴛ ᴡɪᴛʜ ʜᴛᴛᴘ/ʜᴛᴛᴘs.",
                reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton('‹ ʙᴀᴄᴋ', 'photos')]]))
    except ListenerTimeout:
        return await query.message.edit_text("**✗ ᴛɪᴍᴇᴏᴜᴛ!**",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton('‹ ʙᴀᴄᴋ', 'photos')]]))

#===============================================================#

@Client.on_callback_query(filters.regex(r"^users_panel(_\d+)?$"))
async def users_panel(client, query):
    if not query.from_user.id in client.admins:
        return await query.answer('✗ ᴏɴʟʏ ᴀᴅᴍɪɴs ᴄᴀɴ ᴜsᴇ ᴛʜɪs!', show_alert=True)
    await query.answer()

    page = 0
    last_part = query.data.split("_")[-1]
    if last_part.isdigit():
        page = int(last_part)

    per_page = 10
    total = await client.mongodb.get_total_users_count()
    users = await client.mongodb.get_users_list(limit=per_page, skip=page * per_page)

    lines = ""
    for u in users:
        uname = f"@{u['username']}" if u.get('username') else "ɴᴏ ᴜsᴇʀɴᴀᴍᴇ"
        name = u.get('first_name', 'ᴜɴᴋɴᴏᴡɴ')
        lines += f"• `{u['_id']}` — {uname} ({name})\n"

    if not lines:
        lines = "_ɴᴏ ᴜsᴇʀs ꜰᴏᴜɴᴅ_"

    msg = f"""<blockquote>✦ ʙᴏᴛ ᴜsᴇʀs</blockquote>
›› **ᴛᴏᴛᴀʟ ᴜsᴇʀs:** `{total}`
›› **ᴘᴀɢᴇ:** `{page + 1}`

{lines}"""

    nav_row = []
    if page > 0:
        nav_row.append(InlineKeyboardButton('‹ ᴘʀᴇᴠ', f'users_panel_{page - 1}'))
    if (page + 1) * per_page < total:
        nav_row.append(InlineKeyboardButton('ɴᴇxᴛ ›', f'users_panel_{page + 1}'))

    rows = []
    if nav_row:
        rows.append(nav_row)
    rows.append([InlineKeyboardButton('🔍 sᴇᴀʀᴄʜ ᴜsᴇʀ', 'search_user')])
    rows.append([InlineKeyboardButton('‹ ʙᴀᴄᴋ', 'settings_page_2')])

    await query.message.edit_text(msg, reply_markup=InlineKeyboardMarkup(rows))


@Client.on_callback_query(filters.regex("^search_user$"))
async def search_user_prompt(client, query):
    if not query.from_user.id in client.admins:
        return await query.answer('✗ ᴏɴʟʏ ᴀᴅᴍɪɴs ᴄᴀɴ ᴜsᴇ ᴛʜɪs!', show_alert=True)
    await query.answer()

    await query.message.edit_text(
        "<blockquote>🔍 sᴇᴀʀᴄʜ ᴜsᴇʀ</blockquote>\n\n__sᴇɴᴅ ᴜsᴇʀ ɪᴅ ᴏʀ @ᴜsᴇʀɴᴀᴍᴇ (60s):__"
    )
    try:
        res = await client.listen(user_id=query.from_user.id, filters=filters.text, timeout=60)
        query_text = res.text.strip()

        user = await client.mongodb.search_user(query_text)
        if not user:
            return await query.message.edit_text(f"**✗ ᴜsᴇʀ `{query_text}` ɴᴏᴛ ꜰᴏᴜɴᴅ!**",
                reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton('‹ ʙᴀᴄᴋ', 'users_panel')]]))

        uname = f"@{user['username']}" if user.get('username') else "ɴᴏ ᴜsᴇʀɴᴀᴍᴇ"
        name = user.get('first_name', 'ᴜɴᴋɴᴏᴡɴ')
        is_banned = user.get('ban', False)
        is_pro = await client.mongodb.is_pro(user['_id'])

        msg = f"""<blockquote>✦ ᴜsᴇʀ ꜰᴏᴜɴᴅ</blockquote>
›› **ɪᴅ:** `{user['_id']}`
›› **ᴜsᴇʀɴᴀᴍᴇ:** {uname}
›› **ɴᴀᴍᴇ:** {name}
›› **ʙᴀɴɴᴇᴅ:** {"✓ ʏᴇs" if is_banned else "✗ ɴᴏ"}
›› **ᴘʀᴇᴍɪᴜᴍ:** {"✓ ʏᴇs" if is_pro else "✗ ɴᴏ"}"""

        await query.message.edit_text(msg,
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton('‹ ʙᴀᴄᴋ', 'users_panel')]]))

    except ListenerTimeout:
        await query.message.edit_text("**✗ ᴛɪᴍᴇᴏᴜᴛ!**",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton('‹ ʙᴀᴄᴋ', 'users_panel')]]))