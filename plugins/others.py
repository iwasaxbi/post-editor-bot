from pyrogram import Client, filters
from pyrogram.types import CallbackQuery, Message, InlineKeyboardButton, InlineKeyboardMarkup, InputMediaPhoto
from helper.bot_api import api_btn, edit_styled_media, edit_styled_caption, edit_styled_text
from config import MSG_EFFECT
from pyrogram.errors.pyromod import ListenerTimeout
import random
import asyncio

#===============================================================#

@Client.on_message(filters.command('db') & filters.private)
async def db_channels_command(client: Client, message: Message):
    if message.from_user.id not in client.admins:
        return await message.reply(client.reply_text)
    
    db_channels = getattr(client, 'db_channels', {})
    primary_db = getattr(client, 'primary_db_channel', client.db)
    
    if db_channels:
        channel_list = []
        for channel_id_str, channel_data in db_channels.items():
            channel_name = channel_data.get('name', 'ᴜɴᴋɴᴏᴡɴ')
            is_primary = "✓ ᴘʀɪᴍᴀʀʏ" if channel_data.get('is_primary', False) else "• sᴇᴄᴏɴᴅᴀʀʏ"
            is_active = "✓ ᴀᴄᴛɪᴠᴇ" if channel_data.get('is_active', True) else "✗ ɪɴᴀᴄᴛɪᴠᴇ"
            channel_list.append(f"• `{channel_name}` (`{channel_id_str}`)\n  {is_primary} | {is_active}")
        channels_display = "\n\n".join(channel_list)
    else:
        channels_display = "_ɴᴏ ᴀᴅᴅɪᴛɪᴏɴᴀʟ ᴅᴀᴛᴀʙᴀsᴇ ᴄʜᴀɴɴᴇʟs ᴄᴏɴғɪɢᴜʀᴇᴅ_"
    
    msg = f"""<blockquote>✦ ᴅᴀᴛᴀʙᴀsᴇ ᴄʜᴀɴɴᴇʟs ᴍᴀɴᴀɢᴇᴍᴇɴᴛ</blockquote>

›› **ᴄᴜʀʀᴇɴᴛ ᴘʀɪᴍᴀʀʏ ᴅʙ:** `{primary_db}`
›› **ᴛᴏᴛᴀʟ ᴅʙ ᴄʜᴀɴɴᴇʟs:** `{len(db_channels)}`

**ᴄᴏɴғɪɢᴜʀᴇᴅ ᴄʜᴀɴɴᴇʟs:**
{channels_display}

__ᴜsᴇ ᴛʜᴇ ʙᴜᴛᴛᴏɴs ʙᴇʟᴏᴡ ᴛᴏ ᴍᴀɴᴀɢᴇ ʏᴏᴜʀ ᴅᴀᴛᴀʙᴀsᴇ ᴄʜᴀɴɴᴇʟs!__
"""
    
    reply_markup = InlineKeyboardMarkup([
        [InlineKeyboardButton('›› ᴀᴅᴅ ᴅʙ ᴄʜᴀɴɴᴇʟ', 'add_db_channel')],
        [InlineKeyboardButton('›› ʀᴇᴍᴏᴠᴇ ᴅʙ ᴄʜᴀɴɴᴇʟ', 'rm_db_channel')],
        [InlineKeyboardButton('›› sᴇᴛ ᴘʀɪᴍᴀʀʏ', 'set_primary_db')],
        [InlineKeyboardButton('›› ᴛᴏɢɢʟᴇ sᴛᴀᴛᴜs', 'toggle_db_status')],
        [InlineKeyboardButton('›› ᴠɪᴇᴡ ᴅᴇᴛᴀɪʟs', 'db_details')]
    ])
    
    await message.reply(msg, reply_markup=reply_markup)

#===============================================================#

@Client.on_callback_query(filters.regex("^db_details$"))
async def db_details(client, query):
    if not query.from_user.id in client.admins:
        return await query.answer('✗ ᴏɴʟʏ ᴀᴅᴍɪɴs ᴄᴀɴ ᴜsᴇ ᴛʜɪs!', show_alert=True)
    
    await query.answer()
    
    db_channels = getattr(client, 'db_channels', {})
    primary_db = getattr(client, 'primary_db_channel', client.db)
    
    msg = f"""<blockquote>✦ ᴅᴇᴛᴀɪʟᴇᴅ ᴅʙ ᴄʜᴀɴɴᴇʟs ɪɴғᴏʀᴍᴀᴛɪᴏɴ</blockquote>

›› **ᴘʀɪᴍᴀʀʏ ᴅʙ ᴄʜᴀɴɴᴇʟ:** `{primary_db}`
›› **ᴛᴏᴛᴀʟ ᴄᴏɴғɪɢᴜʀᴇᴅ:** `{len(db_channels)}`

"""
    
    if db_channels:
        for i, (channel_id_str, channel_data) in enumerate(db_channels.items(), 1):
            channel_name = channel_data.get('name', 'ᴜɴᴋɴᴏᴡɴ')
            is_primary = channel_data.get('is_primary', False)
            is_active = channel_data.get('is_active', True)
            added_by = channel_data.get('added_by', 'ᴜɴᴋɴᴏᴡɴ')
            status_emoji = "✓" if is_primary else "•"
            active_emoji = "✓" if is_active else "✗"
            msg += f"""**{i}. {channel_name}**
- **ɪᴅ:** `{channel_id_str}`
- **sᴛᴀᴛᴜs:** {status_emoji} {'ᴘʀɪᴍᴀʀʏ' if is_primary else 'sᴇᴄᴏɴᴅᴀʀʏ'}
- **ᴀᴄᴛɪᴠᴇ:** {active_emoji} {'ʏᴇs' if is_active else 'ɴᴏ'}
- **ᴀᴅᴅᴇᴅ ʙʏ:** `{added_by}`

"""
    else:
        msg += "_ɴᴏ ᴀᴅᴅɪᴛɪᴏɴᴀʟ ᴅᴀᴛᴀʙᴀsᴇ ᴄʜᴀɴɴᴇʟs ᴄᴏɴғɪɢᴜʀᴇᴅ_\n\n"
    
    msg += """**✦ ɴᴏᴛᴇs:**
- ᴘʀɪᴍᴀʀʏ ᴄʜᴀɴɴᴇʟ ɪs ᴜsᴇᴅ ғɪʀsᴛ ғᴏʀ ʀᴇᴛʀɪᴇᴠɪɴɢ ғɪʟᴇs
- sᴇᴄᴏɴᴅᴀʀʏ ᴄʜᴀɴɴᴇʟs ᴀʀᴇ ᴜsᴇᴅ ᴀs ғᴀʟʟʙᴀᴄᴋ
- ɪɴᴀᴄᴛɪᴠᴇ ᴄʜᴀɴɴᴇʟs ᴀʀᴇ sᴋɪᴘᴘᴇᴅ ᴅᴜʀɪɴɢ ғɪʟᴇ ʀᴇᴛʀɪᴇᴠᴀʟ
- ʏᴏᴜ ᴄᴀɴ ʜᴀᴠᴇ ᴍᴜʟᴛɪᴘʟᴇ ᴅʙ ᴄʜᴀɴɴᴇʟs ғᴏʀ ʙᴇᴛᴛᴇʀ ʀᴇʟɪᴀʙɪʟɪᴛʏ"""
    
    reply_markup = InlineKeyboardMarkup([
        [InlineKeyboardButton('‹ ʙᴀᴄᴋ ᴛᴏ ᴍᴀɴᴀɢᴇᴍᴇɴᴛ', 'back_to_db_management')]
    ])
    
    await query.message.edit_text(msg, reply_markup=reply_markup)

#===============================================================#

@Client.on_callback_query(filters.regex("^back_to_db_management$"))
async def back_to_db_management(client, query):
    if not query.from_user.id in client.admins:
        return await query.answer('✗ ᴏɴʟʏ ᴀᴅᴍɪɴs ᴄᴀɴ ᴜsᴇ ᴛʜɪs!', show_alert=True)
    
    await query.answer()
    
    db_channels = getattr(client, 'db_channels', {})
    primary_db = getattr(client, 'primary_db_channel', client.db)
    
    if db_channels:
        channel_list = []
        for channel_id_str, channel_data in db_channels.items():
            channel_name = channel_data.get('name', 'ᴜɴᴋɴᴏᴡɴ')
            is_primary = "✓ ᴘʀɪᴍᴀʀʏ" if channel_data.get('is_primary', False) else "• sᴇᴄᴏɴᴅᴀʀʏ"
            is_active = "✓ ᴀᴄᴛɪᴠᴇ" if channel_data.get('is_active', True) else "✗ ɪɴᴀᴄᴛɪᴠᴇ"
            channel_list.append(f"• `{channel_name}` (`{channel_id_str}`)\n  {is_primary} | {is_active}")
        channels_display = "\n\n".join(channel_list)
    else:
        channels_display = "_ɴᴏ ᴀᴅᴅɪᴛɪᴏɴᴀʟ ᴅᴀᴛᴀʙᴀsᴇ ᴄʜᴀɴɴᴇʟs ᴄᴏɴғɪɢᴜʀᴇᴅ_"
    
    msg = f"""<blockquote>✦ ᴅᴀᴛᴀʙᴀsᴇ ᴄʜᴀɴɴᴇʟs ᴍᴀɴᴀɢᴇᴍᴇɴᴛ</blockquote>

›› **ᴄᴜʀʀᴇɴᴛ ᴘʀɪᴍᴀʀʏ ᴅʙ:** `{primary_db}`
›› **ᴛᴏᴛᴀʟ ᴅʙ ᴄʜᴀɴɴᴇʟs:** `{len(db_channels)}`

**ᴄᴏɴғɪɢᴜʀᴇᴅ ᴄʜᴀɴɴᴇʟs:**
{channels_display}

__ᴜsᴇ ᴛʜᴇ ʙᴜᴛᴛᴏɴs ʙᴇʟᴏᴡ ᴛᴏ ᴍᴀɴᴀɢᴇ ʏᴏᴜʀ ᴅᴀᴛᴀʙᴀsᴇ ᴄʜᴀɴɴᴇʟs!__
"""
    
    reply_markup = InlineKeyboardMarkup([
        [InlineKeyboardButton('›› ᴀᴅᴅ ᴅʙ ᴄʜᴀɴɴᴇʟ', 'add_db_channel')],
        [InlineKeyboardButton('›› ʀᴇᴍᴏᴠᴇ ᴅʙ ᴄʜᴀɴɴᴇʟ', 'rm_db_channel')],
        [InlineKeyboardButton('›› sᴇᴛ ᴘʀɪᴍᴀʀʏ', 'set_primary_db')],
        [InlineKeyboardButton('›› ᴛᴏɢɢʟᴇ sᴛᴀᴛᴜs', 'toggle_db_status')],
        [InlineKeyboardButton('›› ᴠɪᴇᴡ ᴅᴇᴛᴀɪʟs', 'db_details')]
    ])
    
    await query.message.edit_text(msg, reply_markup=reply_markup)

#===============================================================#

@Client.on_message(filters.command(['adddb', 'add_db']) & filters.private)
async def quick_add_db(client: Client, message: Message):
    if message.from_user.id not in client.admins:
        return await message.reply(client.reply_text)
    
    args = message.text.split()
    if len(args) < 2:
        return await message.reply("""<blockquote>✦ ᴀᴅᴅ ᴅᴀᴛᴀʙᴀsᴇ ᴄʜᴀɴɴᴇʟ</blockquote>

›› **ᴜsᴀɢᴇ:** `/adddb <channel_id>`
›› **ᴇxᴀᴍᴘʟᴇ:** `/adddb -1001234567890`

**ɴᴏᴛᴇ:** ᴍᴀᴋᴇ sᴜʀᴇ ᴛʜᴇ ʙᴏᴛ ɪs ᴀᴅᴍɪɴ ɪɴ ᴛʜᴇ ᴄʜᴀɴɴᴇʟ!""")
    
    try:
        channel_id = int(args[1])
    except ValueError:
        return await message.reply("**✗ ɪɴᴠᴀʟɪᴅ ᴄʜᴀɴɴᴇʟ ɪᴅ!**")
    
    db_channels = getattr(client, 'db_channels', {})
    if str(channel_id) in db_channels:
        return await message.reply(f"**✗ ᴄʜᴀɴɴᴇʟ `{channel_id}` ɪs ᴀʟʀᴇᴀᴅʏ ᴀᴅᴅᴇᴅ!**")
    
    try:
        chat = await client.get_chat(channel_id)
        test_msg = await client.send_message(chat_id=channel_id, text="ᴛᴇsᴛɪɴɢ ᴅʙ ᴄʜᴀɴɴᴇʟ ᴀᴄᴄᴇss")
        await test_msg.delete()
        
        channel_data = {
            'name': chat.title,
            'is_primary': len(db_channels) == 0,
            'is_active': True,
            'added_by': message.from_user.id
        }
        
        await client.mongodb.add_db_channel(channel_id, channel_data)
        
        if not hasattr(client, 'db_channels'):
            client.db_channels = {}
        client.db_channels[str(channel_id)] = channel_data
        
        if channel_data['is_primary']:
            client.primary_db_channel = channel_id
            await client.mongodb.set_primary_db_channel(channel_id)
        
        await message.reply(f"""**✓ ᴅᴀᴛᴀʙᴀsᴇ ᴄʜᴀɴɴᴇʟ ᴀᴅᴅᴇᴅ!**

›› **ᴄʜᴀɴɴᴇʟ:** `{chat.title}`
›› **ɪᴅ:** `{channel_id}`
›› **sᴛᴀᴛᴜs:** {'ᴘʀɪᴍᴀʀʏ' if channel_data['is_primary'] else 'sᴇᴄᴏɴᴅᴀʀʏ'}""")
    
    except Exception as e:
        await message.reply(f"**✗ ᴇʀʀᴏʀ:** `{str(e)}`")

#===============================================================#

@Client.on_message(filters.command(['removedb', 'rm_db']) & filters.private)
async def quick_remove_db(client: Client, message: Message):
    if message.from_user.id not in client.admins:
        return await message.reply(client.reply_text)
    
    args = message.text.split()
    if len(args) < 2:
        db_channels = getattr(client, 'db_channels', {})
        if not db_channels:
            return await message.reply("**✗ ɴᴏ ᴅᴀᴛᴀʙᴀsᴇ ᴄʜᴀɴɴᴇʟs ᴛᴏ ʀᴇᴍᴏᴠᴇ!**")
        
        msg = """<blockquote>✦ ʀᴇᴍᴏᴠᴇ ᴅᴀᴛᴀʙᴀsᴇ ᴄʜᴀɴɴᴇʟ</blockquote>

›› **ᴜsᴀɢᴇ:** `/removedb <channel_id>`

**ᴀᴠᴀɪʟᴀʙʟᴇ ᴄʜᴀɴɴᴇʟs:**
"""
        for channel_id_str, channel_data in db_channels.items():
            channel_name = channel_data.get('name', 'ᴜɴᴋɴᴏᴡɴ')
            is_primary = " (ᴘʀɪᴍᴀʀʏ)" if channel_data.get('is_primary', False) else ""
            msg += f"• `{channel_name}` - `{channel_id_str}`{is_primary}\n"
        
        return await message.reply(msg)
    
    try:
        channel_id = int(args[1])
    except ValueError:
        return await message.reply("**✗ ɪɴᴠᴀʟɪᴅ ᴄʜᴀɴɴᴇʟ ɪᴅ!**")
    
    db_channels = getattr(client, 'db_channels', {})
    
    if str(channel_id) not in db_channels:
        return await message.reply(f"**✗ ᴄʜᴀɴɴᴇʟ `{channel_id}` ɴᴏᴛ ғᴏᴜɴᴅ!**")
    
    if db_channels[str(channel_id)].get('is_primary', False) and len(db_channels) > 1:
        return await message.reply("**✗ ᴄᴀɴɴᴏᴛ ʀᴇᴍᴏᴠᴇ ᴘʀɪᴍᴀʀʏ ᴄʜᴀɴɴᴇʟ!**\n\n__ᴘʟᴇᴀsᴇ sᴇᴛ ᴀɴᴏᴛʜᴇʀ ᴄʜᴀɴɴᴇʟ ᴀs ᴘʀɪᴍᴀʀʏ ғɪʀsᴛ.__")
    
    channel_name = db_channels[str(channel_id)].get('name', 'ᴜɴᴋɴᴏᴡɴ')
    await client.mongodb.remove_db_channel(channel_id)
    del client.db_channels[str(channel_id)]
    
    await message.reply(f"""**✓ ʀᴇᴍᴏᴠᴇᴅ!**

›› **ʀᴇᴍᴏᴠᴇᴅ:** `{channel_name}` (`{channel_id}`)""")

#===============================================================#

async def _pick_random_photo(client, photo_type: str, fallback_key: str) -> str:
    try:
        pool = await client.mongodb.get_random_photos(photo_type)
        if pool:
            return random.choice(pool)
    except Exception as e:
        client.LOGGER(__name__, client.name).warning(
            f"Random photo pool fetch failed for {photo_type}: {e}"
        )
    return client.messages.get(fallback_key, "")

#===============================================================#

async def _smooth_edit_styled(query: CallbackQuery, caption: str, api_buttons: list, fallback_buttons: list, photo: str = ""):
    chat_id = query.message.chat.id
    msg_id = query.message.id
    ok = False

    if photo and query.message.photo:
        ok = await edit_styled_media(chat_id, msg_id, photo, caption, api_buttons)
        if not ok:
            ok = await edit_styled_caption(chat_id, msg_id, caption, api_buttons)
    elif query.message.photo:
        ok = await edit_styled_caption(chat_id, msg_id, caption, api_buttons)
    else:
        ok = await edit_styled_text(chat_id, msg_id, caption, api_buttons)

    if not ok:
        markup = InlineKeyboardMarkup(fallback_buttons)
        try:
            if photo and query.message.photo:
                await query.message.edit_media(
                    media=InputMediaPhoto(media=photo, caption=caption),
                    reply_markup=markup
                )
            elif query.message.photo:
                await query.message.edit_caption(caption=caption, reply_markup=markup)
            else:
                await query.message.edit_text(text=caption, reply_markup=markup, disable_web_page_preview=True)
        except Exception:
            try:
                await query.message.edit_caption(caption=caption, reply_markup=markup)
            except Exception:
                await query.message.edit_text(text=caption, reply_markup=markup, disable_web_page_preview=True)

    await query.answer()

#===============================================================#

@Client.on_callback_query(filters.regex('^home$'))
async def home(client: Client, query: CallbackQuery):
    user_id = query.from_user.id

    api_buttons = []
    fallback_buttons = []

    if user_id in client.admins:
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

    home_photo = await _pick_random_photo(client, "HOME", "START_PHOTO")
    await _smooth_edit_styled(query, start_caption, api_buttons, fallback_buttons, home_photo)

#===============================================================#

@Client.on_callback_query(filters.regex('^how_to_use$'))
async def how_to_use(client: Client, query: CallbackQuery):
    api_buttons = [
        [
            api_btn("⌘ ᴏᴡɴᴇʀ", url="https://t.me/PROAXBI"),
            api_btn("✦ sᴜᴘᴘᴏʀᴛ", url="https://t.me/INSANEAVII")
        ],
        [
            api_btn("‹ ʙᴀᴄᴋ", callback_data="home", style="primary"),
            api_btn("✕ ᴄʟᴏsᴇ ɪᴛ", callback_data="close", style="danger")
        ]
    ]

    fallback_buttons = [
        [
            InlineKeyboardButton("⌘ ᴏᴡɴᴇʀ", url="https://t.me/PROAXBI"),
            InlineKeyboardButton("✦ sᴜᴘᴘᴏʀᴛ", url="https://t.me/INSANEAVII")
        ],
        [
            InlineKeyboardButton("‹ ʙᴀᴄᴋ", callback_data="home"),
            InlineKeyboardButton("✕ ᴄʟᴏsᴇ ɪᴛ", callback_data="close")
        ]
    ]

    caption = (
        "<b>↻ ◈ ʜᴏᴡ ᴛᴏ ᴜsᴇ ᴛʜɪs ʙᴏᴛ</b>\n\n"
        "<blockquote>• <b>ꜰᴏʀ ᴜsᴇʀs:</b>\n"
        "▸ ᴄʟɪᴄᴋ ᴏɴ ᴀɴʏ sʜᴀʀᴇᴅ ꜰɪʟᴇ ᴏʀ ʙᴀᴛᴄʜ ʟɪɴᴋ.\n"
        "▸ ᴊᴏɪɴ ᴛʜᴇ ʀᴇǫᴜɪʀᴇᴅ ᴄʜᴀɴɴᴇʟ(s) ɪꜰ ᴘʀᴏᴍᴘᴛᴇᴅ.\n"
        "▸ ᴄʟɪᴄᴋ <b>ᴛʀʏ ᴀɢᴀɪɴ ↻</b> ᴛᴏ ʀᴇᴄᴇɪᴠᴇ ʏᴏᴜʀ ꜰɪʟᴇs ɪɴsᴛᴀɴᴛʟʏ!\n"
        "▸ ɴᴏ sʜᴏʀᴛᴇɴᴇʀs, ɴᴏ ᴀᴅs — ᴅɪʀᴇᴄᴛ ꜰᴀsᴛ ᴅᴏᴡɴʟᴏᴀᴅ.</blockquote>\n\n"
        "<blockquote>• <b>ꜰᴏʀ ᴀᴅᴍɪɴs:</b>\n"
        "▸ sᴇɴᴅ / ꜰᴏʀᴡᴀʀᴅ ᴀɴʏ ꜰɪʟᴇ ᴛᴏ ɢᴇɴᴇʀᴀᴛᴇ ᴀ sʜᴀʀᴇᴀʙʟᴇ ʟɪɴᴋ.\n"
        "▸ ᴜsᴇ <code>/batch</code> ᴏʀ <code>/genlink</code> ᴛᴏ ᴄʀᴇᴀᴛᴇ ꜰᴏʀᴍᴀᴛᴛᴇᴅ ʙᴀᴛᴄʜ ʟɪɴᴋs.</blockquote>"
    )

    help_photo = await _pick_random_photo(client, "ABOUT", "START_PHOTO")
    await _smooth_edit_styled(query, caption, api_buttons, fallback_buttons, help_photo)

#===============================================================#

@Client.on_callback_query(filters.regex('^channels_menu$'))
async def channels_menu(client: Client, query: CallbackQuery):
    api_buttons = [
        [
            api_btn("‹ ʙᴀᴄᴋ", callback_data="home", style="primary"),
            api_btn("✕ ᴄʟᴏsᴇ ɪᴛ", callback_data="close", style="danger")
        ]
    ]

    fallback_buttons = [
        [
            InlineKeyboardButton("‹ ʙᴀᴄᴋ", callback_data="home"),
            InlineKeyboardButton("✕ ᴄʟᴏsᴇ ɪᴛ", callback_data="close")
        ]
    ]

    caption = (
        "<b>↻ ❖ ᴏᴜʀ ᴏꜰꜰɪᴄɪᴀʟ ɴᴇᴛᴡᴏʀᴋ</b>\n\n"
        "<blockquote>• ᴄʜᴇᴄᴋ ᴏᴜʀ ᴏꜰꜰɪᴄɪᴀʟ ᴄʜᴀɴɴᴇʟs &amp; ᴄᴏᴍᴍᴜɴɪᴛɪᴇs!</blockquote>\n\n"
        "<blockquote expandable>"
        "▸ <b>ᴍᴀɴʜᴡᴀ ʜᴜʙ:</b> <a href='https://t.me/MANHWAFLIXHUB'>ᴍᴀɴʜᴡᴀ ꜰʟɪx</a>\n"
        "▸ <b>ᴏꜰꜰɪᴄɪᴀʟ:</b> <a href='https://t.me/INSANEAVII'>ᴀxʙɪ ᴏꜰꜰɪᴄɪᴀʟ</a>\n"
        "▸ <b>ᴏᴡɴᴇʀ:</b> <a href='https://t.me/PROAXBI'>@ᴘʀᴏᴀxʙɪ</a>"
        "</blockquote>"
    )

    channels_photo = await _pick_random_photo(client, "HOME", "START_PHOTO")
    await _smooth_edit_styled(query, caption, api_buttons, fallback_buttons, channels_photo)

#===============================================================#

@Client.on_callback_query(filters.regex('^about$'))
async def about(client: Client, query: CallbackQuery):
    buttons = [
        [InlineKeyboardButton("‹ ʙᴀᴄᴋ", callback_data="home")],
        [InlineKeyboardButton("✕ ᴄʟᴏsᴇ", callback_data="close")]
    ]

    about_text = client.messages.get('ABOUT', 'No About Message').format(
        owner_id=client.owner,
        bot_username=client.username,
        first=query.from_user.first_name,
        last=query.from_user.last_name,
        username=None if not query.from_user.username else '@' + query.from_user.username,
        mention=query.from_user.mention,
        id=query.from_user.id
    )

    about_photo = await _pick_random_photo(client, "ABOUT", "ABOUT_PHOTO")

    if about_photo:
        await client.send_photo(
            chat_id=query.message.chat.id,
            photo=about_photo,
            caption=about_text,
            reply_markup=InlineKeyboardMarkup(buttons)
        )
        await asyncio.sleep(0.3)
        try:
            await query.message.delete()
        except Exception:
            pass
    else:
        await query.message.edit_text(
            text=about_text,
            reply_markup=InlineKeyboardMarkup(buttons)
        )

#===============================================================#

@Client.on_callback_query(filters.regex('^close$'))
async def close(client: Client, query: CallbackQuery):
    await query.message.delete()
    try:
        await query.message.reply_to_message.delete()
    except:
        pass

#===============================================================#

@Client.on_message(filters.command('ban'))
async def ban(client: Client, message: Message):
    if message.from_user.id not in client.admins:
        return await message.reply(client.reply_text)
    try:
        user_ids = message.text.split(maxsplit=1)[1]
        c = 0
        for user_id in user_ids.split():
            user_id = int(user_id)
            c = c + 1
            if user_id in client.admins:
                continue
            if not await client.mongodb.present_user(user_id):
                await client.mongodb.add_user(user_id, True)
                continue
            else:
                await client.mongodb.ban_user(user_id)
        return await message.reply(f"__{c} users have been banned!__")
    except Exception as e:
        return await message.reply(f"**Error:** `{e}`")

#===============================================================#

@Client.on_message(filters.command('unban'))
async def unban(client: Client, message: Message):
    if message.from_user.id not in client.admins:
        return await message.reply(client.reply_text)
    try:
        user_ids = message.text.split(maxsplit=1)[1]
        c = 0
        for user_id in user_ids.split():
            user_id = int(user_id)
            c = c + 1
            if user_id in client.admins:
                continue
            if not await client.mongodb.present_user(user_id):
                await client.mongodb.add_user(user_id)
                continue
            else:
                await client.mongodb.unban_user(user_id)
        return await message.reply(f"__{c} users have been unbanned!__")
    except Exception as e:
        return await message.reply(f"**Error:** `{e}`")

#===============================================================#

@Client.on_callback_query(filters.regex('^refer_menu$'))
async def refer_menu(client: Client, query: CallbackQuery):
    user_id = query.from_user.id
    db = client.mongodb

    data = await db.get_refer_data(user_id)
    credits = data["credits"]
    referral_count = data["referral_count"]

    bot_username = client.username
    refer_link = f"https://t.me/{bot_username}?start=ref_{user_id}"

    text = (
        "<blockquote>✦ ʀᴇꜰᴇʀ & ᴇᴀʀɴ</blockquote>\n\n"
        f"ʏᴏᴜʀ ʟɪɴᴋ:\n<code>{refer_link}</code>\n\n"
        "<code>"
        "ʀᴇꜰᴇʀʀᴀʟs     ᴄʀᴇᴅɪᴛs\n"
        f"{str(referral_count):<15}{credits}"
        "</code>\n\n"
        "✦ 1 ʀᴇꜰᴇʀʀᴀʟ = 20 ᴄʀᴇᴅɪᴛs\n"
        "✦ 1 ᴄʀᴇᴅɪᴛ = 1 ᴇxᴛʀᴀ ꜰɪʟᴇ"
    )

    markup = InlineKeyboardMarkup([
        [InlineKeyboardButton(
            "sʜᴀʀᴇ",
            url=f"https://t.me/share/url?url={refer_link}"
        )],
        [InlineKeyboardButton("ʜᴏᴍᴇ", callback_data="home")]
    ])

    try:
        await query.message.edit_text(text, reply_markup=markup)
    except Exception:
        await client.send_message(user_id, text, reply_markup=markup)
    await query.answer()

#===============================================================#

@Client.on_callback_query(filters.regex('^preview_menu$'))
async def preview_menu(client: Client, query: CallbackQuery):
    if query.from_user.id not in client.admins:
        return await query.answer("✗ ᴏɴʟʏ ᴀᴅᴍɪɴs", show_alert=True)

    text = (
        "<blockquote>✦ ᴘʀᴇᴠɪᴇᴡ ᴍᴏᴅᴇ</blockquote>\n\n"
        "sᴇʟᴇᴄᴛ ᴡʜᴀᴛ ʏᴏᴜ ᴡᴀɴᴛ ᴛᴏ ᴘʀᴇᴠɪᴇᴡ:"
    )

    markup = InlineKeyboardMarkup([
        [InlineKeyboardButton("ᴡᴀɪᴛ ᴛɪᴍᴇʀ", callback_data="preview_wait")],
        [InlineKeyboardButton("ʟɪᴍɪᴛ ɴᴜᴅɢᴇ", callback_data="preview_limit")],
        [InlineKeyboardButton("ʀᴇꜰᴇʀ ᴍᴇɴᴜ", callback_data="refer_menu")],
        [InlineKeyboardButton("ᴘʟᴀɴs", callback_data="ph_plans")],
        [InlineKeyboardButton("ʜᴏᴍᴇ", callback_data="home")]
    ])

    try:
        await query.message.edit_text(text, reply_markup=markup)
    except Exception:
        await client.send_message(query.from_user.id, text, reply_markup=markup)
    await query.answer()

#===============================================================#

@Client.on_callback_query(filters.regex('^preview_wait$'))
async def preview_wait(client: Client, query: CallbackQuery):
    if query.from_user.id not in client.admins:
        return await query.answer("✗ ᴏɴʟʏ ᴀᴅᴍɪɴs", show_alert=True)

    await query.answer()
    wait_seconds = await client.mongodb.get_free_wait_seconds()
    limit = await client.mongodb.get_daily_limit()

    from plugins.premium_hooks import show_wait_timer
    await show_wait_timer(client, query.from_user.id, wait_seconds, 1, limit)

#===============================================================#

@Client.on_callback_query(filters.regex('^preview_limit$'))
async def preview_limit(client: Client, query: CallbackQuery):
    if query.from_user.id not in client.admins:
        return await query.answer("✗ ᴏɴʟʏ ᴀᴅᴍɪɴs", show_alert=True)

    await query.answer()
    limit = await client.mongodb.get_daily_limit()

    from plugins.premium_hooks import send_limit_nudge
    await send_limit_nudge(client, query.from_user.id, limit, limit)

#===============================================================#

@Client.on_callback_query(filters.regex(r'^getfiles#'))
async def handle_get_files_unlock(client: Client, query: CallbackQuery):
    from helper.helper_func import handle_get_files_unlock as _handler
    await _handler(client, query)

#===============================================================#

FEATURE_INFO = {
    "settings":     "sᴇᴛᴛɪɴɢs — ᴄᴏɴꜰɪɢᴜʀᴇ ꜰsᴜʙ, ᴅʙ ᴄʜᴀɴɴᴇʟs, ᴀᴜᴛᴏ ᴅᴇʟᴇᴛᴇ & ᴍᴏʀᴇ",
    "preview":      "ᴘʀᴇᴠɪᴇᴡ — sᴇᴇ ʜᴏᴡ ᴡᴀɪᴛ ᴛɪᴍᴇʀ & ʟɪᴍɪᴛ ɴᴜᴅɢᴇ ʟᴏᴏᴋ ꜰᴏʀ ᴜsᴇʀs",
    "db":           "ᴅʙ ᴄʜᴀɴɴᴇʟs — ᴍᴀɴᴀɢᴇ ꜰɪʟᴇ sᴛᴏʀᴀɢᴇ ᴄʜᴀɴɴᴇʟs",
    "admins":       "ᴀᴅᴍɪɴs — ᴀᴅᴅ ᴏʀ ʀᴇᴍᴏᴠᴇ ʙᴏᴛ ᴀᴅᴍɪɴs",
    "photos":       "ᴘʜᴏᴛᴏs — ᴍᴀɴᴀɢᴇ ʀᴀɴᴅᴏᴍ ᴘʜᴏᴛᴏ ᴘᴏᴏʟs ꜰᴏʀ ᴇᴠᴇʀʏ sᴇᴄᴛɪᴏɴ",
    "texts":        "ᴛᴇxᴛs — ᴇᴅɪᴛ sᴛᴀʀᴛ, ꜰsᴜʙ, ᴀʙᴏᴜᴛ & ʀᴇᴘʟʏ ᴍᴇssᴀɢᴇs",
    "postmanager":  "ᴘᴏsᴛ ᴍᴀɴᴀɢᴇʀ — ᴀᴜᴛᴏ-ᴅᴇᴛᴇᴄᴛ & ᴘᴏsᴛ ꜰɪʟᴇs ᴛᴏ ᴄʜᴀɴɴᴇʟs",
    "broadcast":    "ʙʀᴏᴀᴅᴄᴀsᴛ — sᴇɴᴅ ᴍᴇssᴀɢᴇ ᴛᴏ ᴀʟʟ ʙᴏᴛ ᴜsᴇʀs",
}

@Client.on_callback_query(filters.regex('^help_page_1$'))
async def help_page_1(client: Client, query: CallbackQuery):
    buttons = [
        [InlineKeyboardButton("sᴇᴛᴛɪɴɢs", callback_data="locked_feature#settings")],
        [InlineKeyboardButton("ᴘʀᴇᴠɪᴇᴡ", callback_data="locked_feature#preview")],
        [InlineKeyboardButton("ᴅʙ ᴄʜᴀɴɴᴇʟs", callback_data="locked_feature#db")],
        [InlineKeyboardButton("ᴀᴅᴍɪɴs", callback_data="locked_feature#admins")],
        [InlineKeyboardButton("ᴘʜᴏᴛᴏs", callback_data="locked_feature#photos")],
        [InlineKeyboardButton("ᴛᴇxᴛs", callback_data="locked_feature#texts")],
        [InlineKeyboardButton("ᴘᴏsᴛ ᴍᴀɴᴀɢᴇʀ", callback_data="locked_feature#postmanager")],
        [InlineKeyboardButton("ʙʀᴏᴀᴅᴄᴀsᴛ", callback_data="locked_feature#broadcast")],
        [InlineKeyboardButton("ʙᴀᴄᴋ", callback_data="home"), InlineKeyboardButton("ʜᴏᴍᴇ", callback_data="home")]
    ]

    text = (
        "<blockquote>✦ ʙᴏᴛ ꜰᴇᴀᴛᴜʀᴇs</blockquote>\n"
        "›› ᴛᴀᴘ ᴀɴʏ ꜰᴇᴀᴛᴜʀᴇ ᴛᴏ sᴇᴇ ᴡʜᴀᴛ ɪᴛ ᴅᴏᴇs"
    )

    try:
        await query.message.edit_text(text, reply_markup=InlineKeyboardMarkup(buttons))
    except Exception:
        await client.send_message(query.from_user.id, text, reply_markup=InlineKeyboardMarkup(buttons))
    await query.answer()


@Client.on_callback_query(filters.regex(r'^locked_feature#(\w+)$'))
async def locked_feature(client: Client, query: CallbackQuery):
    key = query.data.split("#", 1)[1]
    desc = FEATURE_INFO.get(key, "")
    await query.answer(
        f"✦ {desc}\n\n›› ꜰᴏʀ ᴏᴡɴᴇʀ & ᴀᴅᴍɪɴs ᴏɴʟʏ, ᴄᴏɴᴛᴀᴄᴛ ᴏᴡɴᴇʀ ꜰᴏʀ ᴀᴄᴄᴇss",
        show_alert=True
    )

#===============================================================#

@Client.on_callback_query(filters.regex('^my_profile$'))
async def my_profile(client: Client, query: CallbackQuery):
    user_id = query.from_user.id
    db = client.mongodb

    is_pro = await db.is_pro(user_id)
    plan_status = "✓ ᴘʀᴇᴍɪᴜᴍ" if is_pro else "✗ ꜰʀᴇᴇ"

    expiry_text = "ɴᴇᴠᴇʀ (ʟɪꜰᴇᴛɪᴍᴇ)"
    if is_pro:
        expiry = await db.get_expiry_date(user_id)
        if expiry:
            expiry_text = expiry.strftime("%d %b %Y")

    used = await db.get_daily_usage(user_id)
    limit = await db.get_daily_limit()
    usage_text = "ᴜɴʟɪᴍɪᴛᴇᴅ" if is_pro else f"{used}/{limit}"

    refer_data = await db.get_refer_data(user_id)
    credits = refer_data["credits"]
    referral_count = refer_data["referral_count"]

    text = (
        "<blockquote>✦ ʏᴏᴜʀ ᴘʀᴏꜰɪʟᴇ</blockquote>\n\n"
        f"›› ᴘʟᴀɴ: {plan_status}\n"
        f"›› ᴇxᴘɪʀʏ: {expiry_text}\n"
        f"›› ᴛᴏᴅᴀʏ'ꜱ ᴜꜱᴀɢᴇ: {usage_text}\n"
        f"›› ʀᴇꜰᴇʀʀᴀʟꜱ: {referral_count}\n"
        f"›› ᴄʀᴇᴅɪᴛꜱ: {credits}"
    )

    buttons = [
        [InlineKeyboardButton("ᴘʀᴇᴍɪᴜᴍ", callback_data="ph_plans")],
        [InlineKeyboardButton("ʜᴏᴍᴇ", callback_data="home")]
    ]

    try:
        await query.message.edit_text(text, reply_markup=InlineKeyboardMarkup(buttons))
    except Exception:
        await client.send_message(user_id, text, reply_markup=InlineKeyboardMarkup(buttons))
    await query.answer()

#===============================================================#

@Client.on_message(filters.command('cleanupusers') & filters.private)
async def cleanup_users_command(client: Client, message: Message):
    if message.from_user.id not in client.admins:
        return await message.reply(client.reply_text)

    removed = await client.mongodb.cleanup_corrupt_users()
    await message.reply(f"**✓ ᴄʟᴇᴀɴᴜᴘ ᴅᴏɴᴇ!**\n\n›› ʀᴇᴍᴏᴠᴇᴅ `{removed}` ᴄᴏʀʀᴜᴘᴛ ᴇɴᴛʀɪᴇs")

#===============================================================#

@Client.on_message(filters.command('resetstate') & filters.private)
async def reset_edit_state(client: Client, message: Message):
    if message.from_user.id not in client.admins:
        return await message.reply(client.reply_text)

    from plugins.post_manager import _edit_states
    _edit_states.pop(message.from_user.id, None)
    await message.reply("**✓ sᴛᴀᴛᴇ ʀᴇsᴇᴛ!** ᴀʙ ʟɪɴᴋ ɢᴇɴᴇʀᴀᴛᴏʀ ᴋᴀᴍ ᴋᴀʀᴇɢᴀ.")