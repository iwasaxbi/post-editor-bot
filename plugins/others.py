from pyrogram import Client, filters
from pyrogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from pyrogram.errors.pyromod import ListenerTimeout

from config import OWNER_ID
from plugins.start import invalidate_photo_cache

#===============================================================#

@Client.on_callback_query(filters.regex("^settings$"))
async def settings(client, query):
    if query.from_user.id not in client.admins and query.from_user.id != OWNER_ID:
        return await query.answer("✗ ᴏɴʟʏ ᴀᴅᴍɪɴs ᴄᴀɴ ᴜsᴇ ᴛʜɪs!", show_alert=True)

    total_fsub = len(client.fsub_dict)
    request_enabled = sum(1 for data in client.fsub_dict.values() if data[2])
    timer_enabled = sum(1 for data in client.fsub_dict.values() if data[3] > 0)

    msg = f"""<blockquote>✦ sᴇᴛᴛɪɴɢs ᴏғ @{client.username}</blockquote>
›› **ꜰꜱᴜʙ ᴄʜᴀɴɴᴇʟs:** `{total_fsub}` (ʀᴇǫᴜᴇsᴛ: {request_enabled}, ᴛɪᴍᴇʀ: {timer_enabled})
›› **ᴀᴅᴍɪɴs:** `{len(client.admins)}`
›› **sᴛᴀʀᴛ ᴍᴇssᴀɢᴇ:** `{"✓ sᴇᴛ" if client.messages.get('START') else "✗ ɴᴏᴛ sᴇᴛ"}`
›› **sᴛᴀʀᴛ ɪᴍᴀɢᴇ:** `{"✓ sᴇᴛ" if client.messages.get('START_PHOTO') else "✗ ɴᴏᴛ sᴇᴛ"}`
›› **ꜰꜱᴜʙ ᴍᴇssᴀɢᴇ:** `{"✓ sᴇᴛ" if client.messages.get('FSUB') else "✗ ɴᴏᴛ sᴇᴛ"}`
›› **ꜰꜱᴜʙ ɪᴍᴀɢᴇ:** `{"✓ sᴇᴛ" if client.messages.get('FSUB_PHOTO') else "✗ ɴᴏᴛ sᴇᴛ"}`
›› **ᴀʙᴏᴜᴛ ᴍᴇssᴀɢᴇ:** `{"✓ sᴇᴛ" if client.messages.get('ABOUT') else "✗ ɴᴏᴛ sᴇᴛ"}`
›› **ʀᴇᴘʟʏ ᴍᴇssᴀɢᴇ:** `{"✓ sᴇᴛ" if client.reply_text else "✗ ɴᴏᴛ sᴇᴛ"}`"""

    reply_markup = InlineKeyboardMarkup([
        [InlineKeyboardButton("ꜰꜱᴜʙ ᴄʜᴀɴɴᴇʟꜱ", "fsub"), InlineKeyboardButton("ᴀᴅᴍɪɴꜱ", "admins")],
        [InlineKeyboardButton("ᴘʜᴏᴛᴏs", "photos"), InlineKeyboardButton("ᴛᴇxᴛs", "texts")],
        [InlineKeyboardButton("ᴜsᴇʀs", "users_panel"), InlineKeyboardButton("ʜᴏᴍᴇ", "home")],
    ])
    await query.message.edit_text(msg, reply_markup=reply_markup)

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

__ᴜsᴇ ᴛʜᴇ ʙᴜᴛᴛᴏɴs ʙᴇʟᴏᴡ ᴛᴏ ᴀᴅᴅ ᴏʀ ʀᴇᴍᴏᴠᴇ ᴀ ꜰᴏʀᴄᴇ sᴜʙsᴄʀɪᴘᴛɪᴏɴ ᴄʜᴀɴɴᴇʟ.__
"""
    reply_markup = InlineKeyboardMarkup([
        [InlineKeyboardButton("›› ᴀᴅᴅ ᴄʜᴀɴɴᴇʟ", "add_fsub"), InlineKeyboardButton("›› ʀᴇᴍᴏᴠᴇ ᴄʜᴀɴɴᴇʟ", "rm_fsub")],
        [InlineKeyboardButton("‹ ʙᴀᴄᴋ", "settings")],
    ])
    await query.message.edit_text(msg, reply_markup=reply_markup)

#===============================================================#

@Client.on_callback_query(filters.regex("^admins$"))
async def admins(client, query):
    if query.from_user.id != OWNER_ID:
        return await query.answer("This can only be used by owner.", show_alert=True)

    msg = f"""<blockquote>✦ ᴀᴅᴍɪɴ sᴇᴛᴛɪɴɢs</blockquote>
**ᴀᴅᴍɪɴ ɪᴅs:** {", ".join(f"`{a}`" for a in client.admins)}

__ᴜsᴇ ᴛʜᴇ ʙᴜᴛᴛᴏɴs ʙᴇʟᴏᴡ ᴛᴏ ᴀᴅᴅ ᴏʀ ʀᴇᴍᴏᴠᴇ ᴀᴅᴍɪɴs.__
"""
    reply_markup = InlineKeyboardMarkup([
        [InlineKeyboardButton("ᴀᴅᴅ ᴀᴅᴍɪɴ", "add_admin"), InlineKeyboardButton("ʀᴇᴍᴏᴠᴇ ᴀᴅᴍɪɴ", "rm_admin")],
        [InlineKeyboardButton("‹ ʙᴀᴄᴋ", "settings")],
    ])
    await query.message.edit_text(msg, reply_markup=reply_markup)

#===============================================================#

@Client.on_callback_query(filters.regex("^photos$"))
async def photos(client, query):
    try:
        start_pool_count = len(await client.mongodb.get_random_photos("START"))
        fsub_pool_count = len(await client.mongodb.get_random_photos("FSUB"))
        home_pool_count = len(await client.mongodb.get_random_photos("HOME"))
        about_pool_count = len(await client.mongodb.get_random_photos("ABOUT"))
    except Exception:
        start_pool_count = fsub_pool_count = home_pool_count = about_pool_count = 0

    msg = f"""<blockquote>✦ ᴘʜᴏᴛᴏs sᴇᴛᴛɪɴɢs</blockquote>
›› **sᴛᴀʀᴛ ᴘʜᴏᴛᴏ:** `{"✓ sᴇᴛ" if client.messages.get("START_PHOTO") else "✗ ɴᴏᴛ sᴇᴛ"}`
›› **ꜰꜱᴜʙ ᴘʜᴏᴛᴏ:** `{"✓ sᴇᴛ" if client.messages.get("FSUB_PHOTO") else "✗ ɴᴏᴛ sᴇᴛ"}`

**ʀᴀɴᴅᴏᴍ ᴘʜᴏᴛᴏs ᴘᴏᴏʟ:**
›› sᴛᴀʀᴛ: `{start_pool_count}` | ꜰꜱᴜʙ: `{fsub_pool_count}` | ʜᴏᴍᴇ: `{home_pool_count}` | ᴀʙᴏᴜᴛ: `{about_pool_count}`

__sɪɴɢʟᴇ ᴘʜᴏᴛᴏ ɪs ᴜsᴇᴅ ᴀs ꜰᴀʟʟʙᴀᴄᴋ ᴡʜᴇɴ ʀᴀɴᴅᴏᴍ ᴘᴏᴏʟ ɪs ᴇᴍᴘᴛʏ.__
"""
    reply_markup = InlineKeyboardMarkup([
        [
            InlineKeyboardButton(
                ("ꜱᴇᴛ" if not client.messages.get("START_PHOTO") else "ᴄʜᴀɴɢᴇ") + " sᴛᴀʀᴛ ᴘʜᴏᴛᴏ",
                callback_data="add_start_photo",
            ),
            InlineKeyboardButton(
                ("ꜱᴇᴛ" if not client.messages.get("FSUB_PHOTO") else "ᴄʜᴀɴɢᴇ") + " ꜰꜱᴜʙ ᴘʜᴏᴛᴏ",
                callback_data="add_fsub_photo",
            ),
        ],
        [
            InlineKeyboardButton("ʀᴇᴍᴏᴠᴇ sᴛᴀʀᴛ ᴘʜᴏᴛᴏ", callback_data="rm_start_photo"),
            InlineKeyboardButton("ʀᴇᴍᴏᴠᴇ ꜰꜱᴜʙ ᴘʜᴏᴛᴏ", callback_data="rm_fsub_photo"),
        ],
        [InlineKeyboardButton("◈ ʀᴀɴᴅᴏᴍ ᴘʜᴏᴛᴏs ᴘᴏᴏʟ", callback_data="random_photos_menu")],
        [InlineKeyboardButton("‹ ʙᴀᴄᴋ", callback_data="settings")],
    ])
    await query.message.edit_text(msg, reply_markup=reply_markup)

#===============================================================#

@Client.on_callback_query(filters.regex("^random_photos_menu$"))
async def random_photos_menu(client, query):
    if query.from_user.id not in client.admins:
        return await query.answer("✗ ᴏɴʟʏ ᴀᴅᴍɪɴs ᴄᴀɴ ᴜsᴇ ᴛʜɪs!", show_alert=True)
    await query.answer()

    try:
        start_count = len(await client.mongodb.get_random_photos("START"))
        fsub_count = len(await client.mongodb.get_random_photos("FSUB"))
        home_count = len(await client.mongodb.get_random_photos("HOME"))
        about_count = len(await client.mongodb.get_random_photos("ABOUT"))
    except Exception:
        start_count = fsub_count = home_count = about_count = 0

    msg = f"""<blockquote>◈ ʀᴀɴᴅᴏᴍ ᴘʜᴏᴛᴏs ᴘᴏᴏʟ</blockquote>

›› **sᴛᴀʀᴛ:** `{start_count}` | **ꜰꜱᴜʙ:** `{fsub_count}` | **ʜᴏᴍᴇ:** `{home_count}` | **ᴀʙᴏᴜᴛ:** `{about_count}`

__sᴇʟᴇᴄᴛ ᴘᴏᴏʟ ᴛᴏ ᴍᴀɴᴀɢᴇ:__
"""
    reply_markup = InlineKeyboardMarkup([
        [
            InlineKeyboardButton(f"sᴛᴀʀᴛ ({start_count})", callback_data="rp_manage_START"),
            InlineKeyboardButton(f"ꜰꜱᴜʙ ({fsub_count})", callback_data="rp_manage_FSUB"),
        ],
        [
            InlineKeyboardButton(f"ʜᴏᴍᴇ ({home_count})", callback_data="rp_manage_HOME"),
            InlineKeyboardButton(f"ᴀʙᴏᴜᴛ ({about_count})", callback_data="rp_manage_ABOUT"),
        ],
        [InlineKeyboardButton("‹ ʙᴀᴄᴋ", callback_data="photos")],
    ])
    await query.message.edit_text(msg, reply_markup=reply_markup)

#===============================================================#

@Client.on_callback_query(filters.regex(r"^rp_manage_(START|FSUB|HOME|ABOUT)$"))
async def rp_manage_pool(client, query):
    if query.from_user.id not in client.admins:
        return await query.answer("✗ ᴏɴʟʏ ᴀᴅᴍɪɴs ᴄᴀɴ ᴜsᴇ ᴛʜɪs!", show_alert=True)
    await query.answer()

    photo_type = query.data.split("_", 2)[-1]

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

    msg = f"""<blockquote>◈ {photo_type} ᴘᴏᴏʟ</blockquote>

›› **ᴛᴏᴛᴀʟ:** `{len(pool)}`

{pool_display}"""
    reply_markup = InlineKeyboardMarkup([
        [
            InlineKeyboardButton("+ ᴀᴅᴅ", callback_data=f"rp_add_{photo_type}"),
            InlineKeyboardButton("- ʀᴇᴍᴏᴠᴇ", callback_data=f"rp_rm_{photo_type}"),
        ],
        [InlineKeyboardButton("✕ ᴄʟᴇᴀʀ ᴀʟʟ", callback_data=f"rp_clear_{photo_type}")],
        [InlineKeyboardButton("‹ ʙᴀᴄᴋ", callback_data="random_photos_menu")],
    ])
    await query.message.edit_text(msg, reply_markup=reply_markup)

#===============================================================#

@Client.on_callback_query(filters.regex(r"^rp_add_(START|FSUB|HOME|ABOUT)$"))
async def rp_add_photo(client, query):
    if query.from_user.id not in client.admins:
        return await query.answer("✗ ᴏɴʟʏ ᴀᴅᴍɪɴs ᴄᴀɴ ᴜsᴇ ᴛʜɪs!", show_alert=True)
    await query.answer()

    photo_type = query.data.split("_", 2)[-1]
    await query.message.edit_text(
        f"<blockquote>+ ᴀᴅᴅ ᴛᴏ {photo_type} ᴘᴏᴏʟ</blockquote>\n\n__sᴇɴᴅ ᴘʜᴏᴛᴏ ᴏʀ ɪᴍᴀɢᴇ ᴜʀʟ (60s):__"
    )

    try:
        res = await client.listen(user_id=query.from_user.id, filters=(filters.text | filters.photo), timeout=60)

        if res.photo:
            file_id = res.photo.file_id
        elif res.text and res.text.startswith(("https://", "http://")):
            file_id = res.text.strip()
        else:
            return await query.message.edit_text(
                "**✗ ɪɴᴠᴀʟɪᴅ!** sᴇɴᴅ ᴀ ᴘʜᴏᴛᴏ ᴏʀ ʜᴛᴛᴘ/ʜᴛᴛᴘs ᴜʀʟ.",
                reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("‹ ʙᴀᴄᴋ", f"rp_manage_{photo_type}")]]),
            )

        added = await client.mongodb.add_random_photo(photo_type, file_id)
        if added:
            invalidate_photo_cache(photo_type)
            await query.message.edit_text(
                f"**✓ ᴀᴅᴅᴇᴅ ᴛᴏ {photo_type} ᴘᴏᴏʟ!**",
                reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("‹ ʙᴀᴄᴋ", f"rp_manage_{photo_type}")]]),
            )
        else:
            await query.message.edit_text(
                f"**✗ ᴀʟʀᴇᴀᴅʏ ɪɴ {photo_type} ᴘᴏᴏʟ!**",
                reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("‹ ʙᴀᴄᴋ", f"rp_manage_{photo_type}")]]),
            )

    except ListenerTimeout:
        await query.message.edit_text(
            "**✗ ᴛɪᴍᴇᴏᴜᴛ!**",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("‹ ʙᴀᴄᴋ", f"rp_manage_{photo_type}")]]),
        )
    except Exception as e:
        await query.message.edit_text(
            f"**✗ ᴇʀʀᴏʀ:** `{e}`",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("‹ ʙᴀᴄᴋ", f"rp_manage_{photo_type}")]]),
        )

#===============================================================#

@Client.on_callback_query(filters.regex(r"^rp_rm_(START|FSUB|HOME|ABOUT)$"))
async def rp_rm_photo(client, query):
    if query.from_user.id not in client.admins:
        return await query.answer("✗ ᴏɴʟʏ ᴀᴅᴍɪɴs ᴄᴀɴ ᴜsᴇ ᴛʜɪs!", show_alert=True)
    await query.answer()

    photo_type = query.data.split("_", 2)[-1]

    try:
        pool = await client.mongodb.get_random_photos(photo_type)
    except Exception:
        pool = []

    if not pool:
        return await query.message.edit_text(
            f"**✗ {photo_type} ᴘᴏᴏʟ ɪs ᴇᴍᴘᴛʏ!**",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("‹ ʙᴀᴄᴋ", f"rp_manage_{photo_type}")]]),
        )

    pool_display = ""
    for i, pid in enumerate(pool, 1):
        short = pid[:30] + "..." if len(pid) > 30 else pid
        pool_display += f"`{i}.` `{short}`\n"

    await query.message.edit_text(
        f"<blockquote>- ʀᴇᴍᴏᴠᴇ ꜰʀᴏᴍ {photo_type} ᴘᴏᴏʟ</blockquote>\n\n{pool_display}\n__sᴇɴᴅ ɴᴜᴍʙᴇʀ ᴛᴏ ʀᴇᴍᴏᴠᴇ (60s):__"
    )

    try:
        res = await client.listen(user_id=query.from_user.id, filters=filters.text, timeout=60)
        num_text = res.text.strip()

        if not num_text.isdigit():
            return await query.message.edit_text(
                "**✗ sᴇɴᴅ ᴀ ᴠᴀʟɪᴅ ɴᴜᴍʙᴇʀ!**",
                reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("‹ ʙᴀᴄᴋ", f"rp_manage_{photo_type}")]]),
            )

        removed = await client.mongodb.remove_random_photo(photo_type, int(num_text))
        if removed:
            invalidate_photo_cache(photo_type)
            await query.message.edit_text(
                f"**✓ ᴘʜᴏᴛᴏ #{num_text} ʀᴇᴍᴏᴠᴇᴅ!**",
                reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("‹ ʙᴀᴄᴋ", f"rp_manage_{photo_type}")]]),
            )
        else:
            await query.message.edit_text(
                f"**✗ ɪɴᴠᴀʟɪᴅ ɴᴜᴍʙᴇʀ! ᴘᴏᴏʟ ʜᴀs {len(pool)} ᴘʜᴏᴛᴏs.**",
                reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("‹ ʙᴀᴄᴋ", f"rp_manage_{photo_type}")]]),
            )

    except ListenerTimeout:
        await query.message.edit_text(
            "**✗ ᴛɪᴍᴇᴏᴜᴛ!**",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("‹ ʙᴀᴄᴋ", f"rp_manage_{photo_type}")]]),
        )
    except Exception as e:
        await query.message.edit_text(
            f"**✗ ᴇʀʀᴏʀ:** `{e}`",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("‹ ʙᴀᴄᴋ", f"rp_manage_{photo_type}")]]),
        )

#===============================================================#

@Client.on_callback_query(filters.regex(r"^rp_clear_(START|FSUB|HOME|ABOUT)$"))
async def rp_clear_pool(client, query):
    if query.from_user.id not in client.admins:
        return await query.answer("✗ ᴏɴʟʏ ᴀᴅᴍɪɴs ᴄᴀɴ ᴜsᴇ ᴛʜɪs!", show_alert=True)
    await query.answer()

    photo_type = query.data.split("_", 2)[-1]

    try:
        await client.mongodb.clear_random_photos(photo_type)
        invalidate_photo_cache(photo_type)
        await query.message.edit_text(
            f"**✓ {photo_type} ᴘᴏᴏʟ ᴄʟᴇᴀʀᴇᴅ!**",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("‹ ʙᴀᴄᴋ", f"rp_manage_{photo_type}")]]),
        )
    except Exception as e:
        await query.message.edit_text(
            f"**✗ ᴇʀʀᴏʀ:** `{e}`",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("‹ ʙᴀᴄᴋ", f"rp_manage_{photo_type}")]]),
        )

#===============================================================#

@Client.on_callback_query(filters.regex("^texts$"))
async def texts(client, query):
    msg = f"""<blockquote>✦ ᴛᴇxᴛ ᴄᴏɴꜰɪɢᴜʀᴀᴛɪᴏɴ</blockquote>
›› **sᴛᴀʀᴛ:** `{"✓ sᴇᴛ" if client.messages.get('START') else "✗ ɴᴏᴛ sᴇᴛ"}`
›› **ꜰꜱᴜʙ:** `{"✓ sᴇᴛ" if client.messages.get('FSUB') else "✗ ɴᴏᴛ sᴇᴛ"}`
›› **ᴀʙᴏᴜᴛ:** `{"✓ sᴇᴛ" if client.messages.get('ABOUT') else "✗ ɴᴏᴛ sᴇᴛ"}`
›› **ʀᴇᴘʟʏ:** `{"✓ sᴇᴛ" if client.reply_text else "✗ ɴᴏᴛ sᴇᴛ"}`"""
    reply_markup = InlineKeyboardMarkup([
        [InlineKeyboardButton("sᴛᴀʀᴛ ᴛᴇxᴛ", "start_txt"), InlineKeyboardButton("ꜰꜱᴜʙ ᴛᴇxᴛ", "fsub_txt")],
        [InlineKeyboardButton("ʀᴇᴘʟʏ ᴛᴇxᴛ", "reply_txt"), InlineKeyboardButton("ᴀʙᴏᴜᴛ ᴛᴇxᴛ", "about_txt")],
        [InlineKeyboardButton("‹ ʙᴀᴄᴋ", "settings")],
    ])
    await query.message.edit_text(msg, reply_markup=reply_markup)

#===============================================================#

@Client.on_callback_query(filters.regex("^rm_start_photo$"))
async def rm_start_photo(client, query):
    if query.from_user.id not in client.admins and query.from_user.id != OWNER_ID:
        return await query.answer("✗ ᴏɴʟʏ ᴀᴅᴍɪɴs ᴄᴀɴ ᴜsᴇ ᴛʜɪs!", show_alert=True)
    client.messages["START_PHOTO"] = ""
    invalidate_photo_cache("START")
    try:
        await client.mongodb.update_message_setting("START_PHOTO", "")
    except Exception as e:
        client.LOGGER(__name__, client.name).warning(f"Failed to persist START_PHOTO removal: {e}")
    await query.answer("Start photo removed")
    await photos(client, query)

#===============================================================#

@Client.on_callback_query(filters.regex("^rm_fsub_photo$"))
async def rm_fsub_photo(client, query):
    if query.from_user.id not in client.admins and query.from_user.id != OWNER_ID:
        return await query.answer("✗ ᴏɴʟʏ ᴀᴅᴍɪɴs ᴄᴀɴ ᴜsᴇ ᴛʜɪs!", show_alert=True)
    client.messages["FSUB_PHOTO"] = ""
    invalidate_photo_cache("FSUB")
    try:
        await client.mongodb.update_message_setting("FSUB_PHOTO", "")
    except Exception as e:
        client.LOGGER(__name__, client.name).warning(f"Failed to persist FSUB_PHOTO removal: {e}")
    await query.answer("FSub photo removed")
    await photos(client, query)

#===============================================================#

@Client.on_callback_query(filters.regex("^add_start_photo$"))
async def add_start_photo(client, query):
    if query.from_user.id not in client.admins and query.from_user.id != OWNER_ID:
        return await query.answer("✗ ᴏɴʟʏ ᴀᴅᴍɪɴs ᴄᴀɴ ᴜsᴇ ᴛʜɪs!", show_alert=True)
    msg = f"""<blockquote>✦ ᴄʜᴀɴɢᴇ sᴛᴀʀᴛ ɪᴍᴀɢᴇ</blockquote>
›› **ᴄᴜʀʀᴇɴᴛ:** `{"✓ sᴇᴛ" if client.messages.get('START_PHOTO') else "✗ ɴᴏᴛ sᴇᴛ"}`

__sᴇɴᴅ ᴘʜᴏᴛᴏ ᴏʀ ɪᴍᴀɢᴇ ᴜʀʟ (60s):__"""
    await query.answer()
    await query.message.edit_text(msg)
    try:
        res = await client.listen(user_id=query.from_user.id, filters=(filters.text | filters.photo), timeout=60)
        if res.text and res.text.startswith(("https://", "http://")):
            val = res.text.strip()
            client.messages["START_PHOTO"] = val
            invalidate_photo_cache("START")
            try:
                await client.mongodb.update_message_setting("START_PHOTO", val)
            except Exception as e:
                client.LOGGER(__name__, client.name).warning(f"Failed to persist START_PHOTO: {e}")
            return await query.message.edit_text(
                "**✓ sᴛᴀʀᴛ ɪᴍᴀɢᴇ ʟɪɴᴋ sᴇᴛ!**",
                reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("‹ ʙᴀᴄᴋ", "photos")]]),
            )
        elif res.photo:
            loc = res.photo.file_id
            client.messages["START_PHOTO"] = loc
            invalidate_photo_cache("START")
            try:
                await client.mongodb.update_message_setting("START_PHOTO", loc)
            except Exception as e:
                client.LOGGER(__name__, client.name).warning(f"Failed to persist START_PHOTO: {e}")
            return await query.message.edit_text(
                "**✓ sᴛᴀʀᴛ ɪᴍᴀɢᴇ sᴇᴛ!**",
                reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("‹ ʙᴀᴄᴋ", "photos")]]),
            )
        else:
            return await query.message.edit_text(
                "**✗ ɪɴᴠᴀʟɪᴅ!** ᴜʀʟ ᴍᴜsᴛ sᴛᴀʀᴛ ᴡɪᴛʜ ʜᴛᴛᴘ/ʜᴛᴛᴘs.",
                reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("‹ ʙᴀᴄᴋ", "photos")]]),
            )
    except ListenerTimeout:
        return await query.message.edit_text(
            "**✗ ᴛɪᴍᴇᴏᴜᴛ!**",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("‹ ʙᴀᴄᴋ", "photos")]]),
        )

#===============================================================#

@Client.on_callback_query(filters.regex("^add_fsub_photo$"))
async def add_fsub_photo(client, query):
    if query.from_user.id not in client.admins and query.from_user.id != OWNER_ID:
        return await query.answer("✗ ᴏɴʟʏ ᴀᴅᴍɪɴs ᴄᴀɴ ᴜsᴇ ᴛʜɪs!", show_alert=True)
    msg = f"""<blockquote>✦ ᴄʜᴀɴɢᴇ ꜰꜱᴜʙ ɪᴍᴀɢᴇ</blockquote>
›› **ᴄᴜʀʀᴇɴᴛ:** `{"✓ sᴇᴛ" if client.messages.get('FSUB_PHOTO') else "✗ ɴᴏᴛ sᴇᴛ"}`

__sᴇɴᴅ ᴘʜᴏᴛᴏ ᴏʀ ɪᴍᴀɢᴇ ᴜʀʟ (60s):__"""
    await query.answer()
    await query.message.edit_text(msg)
    try:
        res = await client.listen(user_id=query.from_user.id, filters=(filters.text | filters.photo), timeout=60)
        if res.text and res.text.startswith(("https://", "http://")):
            val = res.text.strip()
            client.messages["FSUB_PHOTO"] = val
            invalidate_photo_cache("FSUB")
            try:
                await client.mongodb.update_message_setting("FSUB_PHOTO", val)
            except Exception as e:
                client.LOGGER(__name__, client.name).warning(f"Failed to persist FSUB_PHOTO: {e}")
            return await query.message.edit_text(
                "**✓ ꜰꜱᴜʙ ɪᴍᴀɢᴇ ʟɪɴᴋ sᴇᴛ!**",
                reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("‹ ʙᴀᴄᴋ", "photos")]]),
            )
        elif res.photo:
            loc = res.photo.file_id
            client.messages["FSUB_PHOTO"] = loc
            invalidate_photo_cache("FSUB")
            try:
                await client.mongodb.update_message_setting("FSUB_PHOTO", loc)
            except Exception as e:
                client.LOGGER(__name__, client.name).warning(f"Failed to persist FSUB_PHOTO: {e}")
            return await query.message.edit_text(
                "**✓ ꜰꜱᴜʙ ɪᴍᴀɢᴇ sᴇᴛ!**",
                reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("‹ ʙᴀᴄᴋ", "photos")]]),
            )
        else:
            return await query.message.edit_text(
                "**✗ ɪɴᴠᴀʟɪᴅ!** ᴜʀʟ ᴍᴜsᴛ sᴛᴀʀᴛ ᴡɪᴛʜ ʜᴛᴛᴘ/ʜᴛᴛᴘs.",
                reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("‹ ʙᴀᴄᴋ", "photos")]]),
            )
    except ListenerTimeout:
        return await query.message.edit_text(
            "**✗ ᴛɪᴍᴇᴏᴜᴛ!**",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("‹ ʙᴀᴄᴋ", "photos")]]),
        )

#===============================================================#

@Client.on_callback_query(filters.regex(r"^users_panel(_\d+)?$"))
async def users_panel(client, query):
    if query.from_user.id not in client.admins:
        return await query.answer("✗ ᴏɴʟʏ ᴀᴅᴍɪɴs ᴄᴀɴ ᴜsᴇ ᴛʜɪs!", show_alert=True)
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
        uname = f"@{u['username']}" if u.get("username") else "ɴᴏ ᴜsᴇʀɴᴀᴍᴇ"
        name = u.get("first_name", "ᴜɴᴋɴᴏᴡɴ")
        lines += f"• `{u['_id']}` — {uname} ({name})\n"

    if not lines:
        lines = "_ɴᴏ ᴜsᴇʀs ꜰᴏᴜɴᴅ_"

    msg = f"""<blockquote>✦ ʙᴏᴛ ᴜsᴇʀs</blockquote>
›› **ᴛᴏᴛᴀʟ ᴜsᴇʀs:** `{total}`
›› **ᴘᴀɢᴇ:** `{page + 1}`

{lines}"""

    nav_row = []
    if page > 0:
        nav_row.append(InlineKeyboardButton("‹ ᴘʀᴇᴠ", f"users_panel_{page - 1}"))
    if (page + 1) * per_page < total:
        nav_row.append(InlineKeyboardButton("ɴᴇxᴛ ›", f"users_panel_{page + 1}"))

    rows = []
    if nav_row:
        rows.append(nav_row)
    rows.append([InlineKeyboardButton("◎ sᴇᴀʀᴄʜ ᴜsᴇʀ", "search_user")])
    rows.append([InlineKeyboardButton("‹ ʙᴀᴄᴋ", "settings")])

    await query.message.edit_text(msg, reply_markup=InlineKeyboardMarkup(rows))


@Client.on_callback_query(filters.regex("^search_user$"))
async def search_user_prompt(client, query):
    if query.from_user.id not in client.admins:
        return await query.answer("✗ ᴏɴʟʏ ᴀᴅᴍɪɴs ᴄᴀɴ ᴜsᴇ ᴛʜɪs!", show_alert=True)
    await query.answer()

    await query.message.edit_text(
        "<blockquote>◎ sᴇᴀʀᴄʜ ᴜsᴇʀ</blockquote>\n\n__sᴇɴᴅ ᴜsᴇʀ ɪᴅ ᴏʀ @ᴜsᴇʀɴᴀᴍᴇ (60s):__"
    )
    try:
        res = await client.listen(user_id=query.from_user.id, filters=filters.text, timeout=60)
        query_text = res.text.strip()

        user = await client.mongodb.search_user(query_text)
        if not user:
            return await query.message.edit_text(
                f"**✗ ᴜsᴇʀ `{query_text}` ɴᴏᴛ ꜰᴏᴜɴᴅ!**",
                reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("‹ ʙᴀᴄᴋ", "users_panel")]]),
            )

        uname = f"@{user['username']}" if user.get("username") else "ɴᴏ ᴜsᴇʀɴᴀᴍᴇ"
        name = user.get("first_name", "ᴜɴᴋɴᴏᴡɴ")
        is_banned = user.get("ban", False)

        msg = f"""<blockquote>✦ ᴜsᴇʀ ꜰᴏᴜɴᴅ</blockquote>
›› **ɪᴅ:** `{user['_id']}`
›› **ᴜsᴇʀɴᴀᴍᴇ:** {uname}
›› **ɴᴀᴍᴇ:** {name}
›› **ʙᴀɴɴᴇᴅ:** {"✓ ʏᴇs" if is_banned else "✗ ɴᴏ"}"""

        await query.message.edit_text(
            msg,
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("‹ ʙᴀᴄᴋ", "users_panel")]]),
        )

    except ListenerTimeout:
        await query.message.edit_text(
            "**✗ ᴛɪᴍᴇᴏᴜᴛ!**",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("‹ ʙᴀᴄᴋ", "users_panel")]]),
        )