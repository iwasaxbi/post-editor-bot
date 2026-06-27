from pyrogram import Client, filters
from pyrogram.types import InlineKeyboardMarkup, InlineKeyboardButton, CallbackQuery, Message

#===============================================================#

@Client.on_message(filters.command('help') & filters.private)
async def help_command(client: Client, message: Message):
    msg = f"""<blockquote>✦ ʙᴏᴛ ꜰᴇᴀᴛᴜʀᴇs & ᴘᴀɴᴇʟ ᴏꜰ @{client.username}</blockquote>

›› **ꜰꜱᴜʙ ᴄʜᴀɴɴᴇʟs:** ꜰᴏʀᴄᴇ ꜱᴜʙꜱᴄʀɪᴘᴛɪᴏɴ ᴍᴀɴᴀɢᴇᴍᴇɴᴛ
›› **ᴅʙ ᴄʜᴀɴɴᴇʟs:** ᴅᴀᴛᴀʙᴀꜱᴇ ᴄʜᴀɴɴᴇʟ ᴍᴀɴᴀɢᴇᴍᴇɴᴛ
›› **ᴀᴅᴍɪɴꜱ:** ᴀᴅᴍɪɴ ᴜꜱᴇʀ ᴍᴀɴᴀɢᴇᴍᴇɴᴛ
›› **ᴀᴜᴛᴏ ᴅᴇʟᴇᴛᴇ:** ᴀᴜᴛᴏ ᴅᴇʟᴇᴛᴇ ᴛɪᴍᴇʀ ꜱᴇᴛᴛɪɴɢꜱ
›› **ᴘʀᴏᴛᴇᴄᴛ ᴄᴏɴᴛᴇɴᴛ:** ꜰɪʟᴇ ꜰᴏʀᴡᴀʀᴅ ᴘʀᴏᴛᴇᴄᴛɪᴏɴ
›› **ᴘʜᴏᴛᴏꜱ:** ʙᴏᴛ ɪᴍᴀɢᴇ ᴄᴜꜱᴛᴏᴍɪᴢᴀᴛɪᴏɴ
›› **ᴛᴇxᴛꜱ:** ʙᴏᴛ ᴍᴇꜱꜱᴀɢᴇ ᴄᴜꜱᴛᴏᴍɪᴢᴀᴛɪᴏɴ
›› **ꜱʜᴏʀᴛɴᴇʀ:** ʟɪɴᴋ ꜱʜᴏʀᴛᴇɴᴇʀ ꜱᴇᴛᴛɪɴɢꜱ

__ʙᴇʟᴏᴡ ɪꜱ ᴛʜᴇ ꜰᴜʟʟ ᴀᴅᴍɪɴ ᴘᴀɴᴇʟ — ꜰᴇᴀᴛᴜʀᴇꜱ ᴀʀᴇ 🔒 ʟᴏᴄᴋᴇᴅ ꜰᴏʀ ᴜꜱᴇʀꜱ!__
"""
    reply_markup = InlineKeyboardMarkup([
        [InlineKeyboardButton('ꜰꜱᴜʙ ᴄʜᴀɴɴᴇʟꜱ 🔒', 'help_locked'), InlineKeyboardButton('ᴅʙ ᴄʜᴀɴɴᴇʟꜱ 🔒', 'help_locked')],
        [InlineKeyboardButton('ᴀᴅᴍɪɴꜱ 🔒', 'help_locked'), InlineKeyboardButton('ᴀᴜᴛᴏ ᴅᴇʟᴇᴛᴇ 🔒', 'help_locked')],
        [InlineKeyboardButton('ɴᴇxᴛ ᴘᴀɢᴇ ›› 🔒', 'help_page_2')],
        # FIX: Home aur Close dono buttons add kiye — pehle sirf Close tha,
        # jisse user wapas start message pe nahi ja sakta tha bina /start type kiye.
        [InlineKeyboardButton('🏠 ʜᴏᴍᴇ', 'home'), InlineKeyboardButton('Close', 'close')]
    ])

    start_photo = await client.mongodb.get_message_setting("START_PHOTO", default="")
    if start_photo:
        await client.send_photo(
            chat_id=message.chat.id,
            photo=start_photo,
            caption=msg,
            reply_markup=reply_markup
        )
    else:
        await message.reply(msg, reply_markup=reply_markup)

#===============================================================#

@Client.on_callback_query(filters.regex("^help_page_2$"))
async def help_page_2(client, query):
    msg = f"""<blockquote>✦ ʙᴏᴛ ꜰᴇᴀᴛᴜʀᴇs & ᴘᴀɴᴇʟ ᴏꜰ @{client.username}</blockquote>

›› **ᴘʀᴏᴛᴇᴄᴛ ᴄᴏɴᴛᴇɴᴛ:** ꜰɪʟᴇ ꜰᴏʀᴡᴀʀᴅ ᴘʀᴏᴛᴇᴄᴛɪᴏɴ
›› **ᴘʜᴏᴛᴏꜱ:** ʙᴏᴛ ɪᴍᴀɢᴇ ᴄᴜꜱᴛᴏᴍɪᴢᴀᴛɪᴏɴ
›› **ᴛᴇxᴛꜱ:** ʙᴏᴛ ᴍᴇꜱꜱᴀɢᴇ ᴄᴜꜱᴛᴏᴍɪᴢᴀᴛɪᴏɴ
›› **ꜱʜᴏʀᴛɴᴇʀ:** ʟɪɴᴋ ꜱʜᴏʀᴛᴇɴᴇʀ ꜱᴇᴛᴛɪɴɢꜱ
›› **ʀᴀɴᴅᴏᴍ ᴘʜᴏᴛᴏꜱ:** ʙᴏᴛ ʀᴀɴᴅᴏᴍ ɪᴍᴀɢᴇ ᴘᴏᴏʟ

__ʙᴇʟᴏᴡ ɪꜱ ᴛʜᴇ ꜰᴜʟʟ ᴀᴅᴍɪɴ ᴘᴀɴᴇʟ — ꜰᴇᴀᴛᴜʀᴇꜱ ᴀʀᴇ 🔒 ʟᴏᴄᴋᴇᴅ ꜰᴏʀ ᴜꜱᴇʀꜱ!__
"""
    reply_markup = InlineKeyboardMarkup([
        [InlineKeyboardButton('ᴘʀᴏᴛᴇᴄᴛ ᴄᴏɴᴛᴇɴᴛ 🔒', 'help_locked'), InlineKeyboardButton('ᴘʜᴏᴛᴏꜱ 🔒', 'help_locked')],
        [InlineKeyboardButton('ᴛᴇxᴛꜱ 🔒', 'help_locked'), InlineKeyboardButton('ꜱʜᴏʀᴛɴᴇʀ 🔒', 'help_locked')],
        [InlineKeyboardButton('🎲 ʀᴀɴᴅᴏᴍ ᴘʜᴏᴛᴏꜱ 🔒', 'help_locked')],
        [InlineKeyboardButton('‹‹ ᴘʀᴇᴠ ᴘᴀɢᴇ', 'help_page_1'), InlineKeyboardButton('Close', 'close')]
    ])
    await query.message.edit_caption(msg, reply_markup=reply_markup)

#===============================================================#

@Client.on_callback_query(filters.regex("^help_page_1$"))
async def help_page_1(client, query):
    msg = f"""<blockquote>✦ ʙᴏᴛ ꜰᴇᴀᴛᴜʀᴇs & ᴘᴀɴᴇʟ ᴏꜰ @{client.username}</blockquote>

›› **ꜰꜱᴜʙ ᴄʜᴀɴɴᴇʟs:** ꜰᴏʀᴄᴇ ꜱᴜʙꜱᴄʀɪᴘᴛɪᴏɴ ᴍᴀɴᴀɢᴇᴍᴇɴᴛ
›› **ᴅʙ ᴄʜᴀɴɴᴇʟs:** ᴅᴀᴛᴀʙᴀꜱᴇ ᴄʜᴀɴɴᴇʟ ᴍᴀɴᴀɢᴇᴍᴇɴᴛ
›› **ᴀᴅᴍɪɴꜱ:** ᴀᴅᴍɪɴ ᴜꜱᴇʀ ᴍᴀɴᴀɢᴇᴍᴇɴᴛ
›› **ᴀᴜᴛᴏ ᴅᴇʟᴇᴛᴇ:** ᴀᴜᴛᴏ ᴅᴇʟᴇᴛᴇ ᴛɪᴍᴇʀ ꜱᴇᴛᴛɪɴɢꜱ

__ʙᴇʟᴏᴡ ɪꜱ ᴛʜᴇ ꜰᴜʟʟ ᴀᴅᴍɪɴ ᴘᴀɴᴇʟ — ꜰᴇᴀᴛᴜʀᴇꜱ ᴀʀᴇ 🔒 ʟᴏᴄᴋᴇᴅ ꜰᴏʀ ᴜꜱᴇʀꜱ!__
"""
    reply_markup = InlineKeyboardMarkup([
        [InlineKeyboardButton('ꜰꜱᴜʙ ᴄʜᴀɴɴᴇʟꜱ 🔒', 'help_locked'), InlineKeyboardButton('ᴅʙ ᴄʜᴀɴɴᴇʟꜱ 🔒', 'help_locked')],
        [InlineKeyboardButton('ᴀᴅᴍɪɴꜱ 🔒', 'help_locked'), InlineKeyboardButton('ᴀᴜᴛᴏ ᴅᴇʟᴇᴛᴇ 🔒', 'help_locked')],
        [InlineKeyboardButton('ɴᴇxᴛ ᴘᴀɢᴇ ›› 🔒', 'help_page_2')],
        # FIX: Home button add kiya — help_page_1 callback me bhi sirf Close tha,
        # wapas jaane ka koi rasta nahi tha.
        [InlineKeyboardButton('🏠 ʜᴏᴍᴇ', 'home'), InlineKeyboardButton('Close', 'close')]
    ])
    await query.message.edit_caption(msg, reply_markup=reply_markup)

#===============================================================#

@Client.on_callback_query(filters.regex("^help_locked$"))
async def help_locked(client, query: CallbackQuery):
    # Agar admin hai toh real settings pe bhejo
    if query.from_user.id in client.admins:
        return await query.answer(
            '⛩️ You are an Admin! Use /settings for full access.',
            show_alert=True
        )
    # Normal user ke liye locked alert
    await query.answer(
        '🔒 This feature is only for Admins!\nContact the owner to get access.',
        show_alert=True
    )

#===============================================================#