import asyncio
import random

from pyrogram import Client, filters
from pyrogram.types import (
    CallbackQuery,
    Message,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    InputMediaPhoto,
)

from config import OWNER_ID, MESSAGES
from helper.bot_api import (
    api_btn,
    edit_styled_media,
    edit_styled_caption,
    edit_styled_text,
)

_DEFAULT_HOME_CAPTION = (
    "<blockquote>✦ ʜᴇʏ {username}</blockquote>\n\n"
    "◈ ᴇᴅɪᴛ ᴀɴʏ ᴄʜᴀɴɴᴇʟ ᴘᴏsᴛ — ᴛᴇxᴛ, ᴄᴀᴘᴛɪᴏɴ, ʙᴀɴɴᴇʀ &amp; ɪɴʟɪɴᴇ ʙᴜᴛᴛᴏɴs.\n"
    "› ꜰᴏʀᴡᴀʀᴅ ᴀ ᴄʜᴀɴɴᴇʟ ᴘᴏsᴛ ᴏʀ sᴇɴᴅ /edit ᴛᴏ ɢᴇᴛ sᴛᴀʀᴛᴇᴅ."
)

_DEFAULT_ABOUT_TEXT = (
    "<b>›› ɴᴀᴍᴇ :</b> ᴀxʙɪ ᴘᴏsᴛ ᴇᴅɪᴛᴏʀ ʙᴏᴛ\n"
    "<b>›› ʟᴀɴɢᴜᴀɢᴇ :</b> <a href='https://docs.python.org/3/'>ᴘʏᴛʜᴏɴ 3</a>\n"
    "<b>›› ʟɪʙʀᴀʀʏ :</b> <a href='https://docs.pyrogram.org/'>ᴘʏʀᴏɢʀᴀᴍ ᴠ2</a>\n"
    "<b>›› ᴅᴀᴛᴀʙᴀsᴇ :</b> <a href='https://www.mongodb.com/docs/'>ᴍᴏɴɢᴏᴅʙ</a>"
)

_DEFAULT_REPLY_TEXT = "<b>› ꜰᴏʀᴡᴀʀᴅ ᴀ ᴄʜᴀɴɴᴇʟ ᴘᴏsᴛ ᴏʀ sᴇɴᴅ /edit ᴛᴏ ʙᴇɢɪɴ.</b>"


async def _pick_random_photo(client, photo_type: str, fallback_key: str) -> str:
    try:
        pool = await client.mongodb.get_random_photos(photo_type)
        if pool:
            return random.choice(pool)
    except Exception as e:
        client.LOGGER(__name__, client.name).warning(
            f"Random photo pool fetch failed for {photo_type}: {e}"
        )
    return client.messages.get(fallback_key, "") or MESSAGES.get(fallback_key, "")


def _get_home_caption(client: Client, user) -> str:
    template = client.messages.get("START") or MESSAGES.get("START") or _DEFAULT_HOME_CAPTION

    first_name = user.first_name or "there"
    last_name = user.last_name or ""
    username = f"@{user.username}" if user.username else first_name

    return (
        template
        .replace("{first}", first_name)
        .replace("{last}", last_name)
        .replace("{username}", username)
        .replace("{mention}", user.mention)
        .replace("{id}", str(user.id))
    )


async def _smooth_edit_styled(
    query: CallbackQuery,
    caption: str,
    api_buttons: list,
    fallback_buttons: list,
    photo: str = "",
):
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
                    reply_markup=markup,
                )
            elif query.message.photo:
                await query.message.edit_caption(caption=caption, reply_markup=markup)
            else:
                await query.message.edit_text(
                    text=caption,
                    reply_markup=markup,
                    disable_web_page_preview=True,
                )
        except Exception:
            try:
                await query.message.edit_caption(caption=caption, reply_markup=markup)
            except Exception:
                await query.message.edit_text(
                    text=caption,
                    reply_markup=markup,
                    disable_web_page_preview=True,
                )

    await query.answer()


@Client.on_callback_query(filters.regex("^home$"))
async def home(client: Client, query: CallbackQuery):
    user = query.from_user
    user_id = user.id

    api_buttons = []
    fallback_buttons = []

    if user_id in client.admins or user_id == OWNER_ID:
        api_buttons.append([api_btn("⚙ sᴇᴛᴛɪɴɢs", callback_data="settings")])
        fallback_buttons.append([InlineKeyboardButton("⚙ sᴇᴛᴛɪɴɢs", callback_data="settings")])

    api_buttons.append([
        api_btn("◈ ʜᴏᴡ ᴛᴏ ᴜsᴇ", callback_data="how_to_use", style="primary"),
        api_btn("❖ ᴄʜᴀɴɴᴇʟs", callback_data="channels_menu", style="primary"),
    ])
    api_buttons.append([
        api_btn("✕ ᴄʟᴏsᴇ ɪᴛ", callback_data="close", style="danger"),
    ])

    fallback_buttons.append([
        InlineKeyboardButton("◈ ʜᴏᴡ ᴛᴏ ᴜsᴇ", callback_data="how_to_use"),
        InlineKeyboardButton("❖ ᴄʜᴀɴɴᴇʟs", callback_data="channels_menu"),
    ])
    fallback_buttons.append([
        InlineKeyboardButton("✕ ᴄʟᴏsᴇ ɪᴛ", callback_data="close"),
    ])

    start_caption = _get_home_caption(client, user)
    home_photo = await _pick_random_photo(client, "HOME", "START_PHOTO")
    await _smooth_edit_styled(query, start_caption, api_buttons, fallback_buttons, home_photo)


@Client.on_callback_query(filters.regex("^how_to_use$"))
async def how_to_use(client: Client, query: CallbackQuery):
    api_buttons = [
        [
            api_btn("⌘ ᴏᴡɴᴇʀ", url="https://t.me/PROAXBI"),
            api_btn("✦ sᴜᴘᴘᴏʀᴛ", url="https://t.me/INSANEAVII"),
        ],
        [
            api_btn("‹ ʙᴀᴄᴋ", callback_data="home", style="primary"),
            api_btn("✕ ᴄʟᴏsᴇ ɪᴛ", callback_data="close", style="danger"),
        ],
    ]

    fallback_buttons = [
        [
            InlineKeyboardButton("⌘ ᴏᴡɴᴇʀ", url="https://t.me/PROAXBI"),
            InlineKeyboardButton("✦ sᴜᴘᴘᴏʀᴛ", url="https://t.me/INSANEAVII"),
        ],
        [
            InlineKeyboardButton("‹ ʙᴀᴄᴋ", callback_data="home"),
            InlineKeyboardButton("✕ ᴄʟᴏsᴇ ɪᴛ", callback_data="close"),
        ],
    ]

    caption = (
        "<b>◈ ʜᴏᴡ ᴛᴏ ᴜsᴇ ᴘᴏsᴛ ᴇᴅɪᴛᴏʀ</b>\n\n"
        "› <b>1.</b> ᴀᴅᴅ ᴛʜɪs ʙᴏᴛ ᴀs <b>ᴀᴅᴍɪɴ</b> ɪɴ ʏᴏᴜʀ ᴄʜᴀɴɴᴇʟ ᴡɪᴛʜ <b>ᴇᴅɪᴛ ᴍᴇssᴀɢᴇs</b> ʀɪɢʜᴛs.\n"
        "› <b>2.</b> ꜰᴏʀᴡᴀʀᴅ ᴀɴʏ ᴄʜᴀɴɴᴇʟ ᴘᴏsᴛ ʜᴇʀᴇ (ᴏʀ sᴇɴᴅ <code>/edit</code> ᴡɪᴛʜ ᴀ <code>t.me</code> ʟɪɴᴋ).\n"
        "› <b>3.</b> ᴇᴅɪᴛ ᴛᴇxᴛ, ᴄᴀᴘᴛɪᴏɴ, ʙᴀɴɴᴇʀ, ᴏʀ ɪɴʟɪɴᴇ ʙᴜᴛᴛᴏɴs ꜰʀᴏᴍ ᴛʜᴇ ᴘᴀɴᴇʟ.\n\n"
        "<b>❖ ʙᴜᴛᴛᴏɴ ꜰᴏʀᴍᴀᴛ ɢᴜɪᴅᴇ</b>\n\n"
        "<blockquote><b>1. sɪɴɢʟᴇ ʙᴜᴛᴛᴏɴ</b></blockquote>\n"
        "<code>Watch Now - https://example.com</code>\n\n"
        "<blockquote><b>2. sᴀᴍᴇ ʀᴏᴡ (ᴜsᴇ |)</b></blockquote>\n"
        "<code>Btn 1 - https://a.com | Btn 2 - https://b.com</code>\n\n"
        "<blockquote><b>3. ɴᴇᴡ ʀᴏᴡ</b></blockquote>\n"
        "<code>Row 1 - https://a.com</code>\n"
        "<code>Row 2 - https://b.com</code>\n\n"
        "<blockquote><b>4. ʙᴜᴛᴛᴏɴ ᴄᴏʟᴏʀs (ᴏᴘᴛɪᴏɴᴀʟ)</b></blockquote>\n"
        "<code>Join - https://t.me/x - green</code>\n"
        "ᴄᴏʟᴏʀs: <code>blue</code>, <code>green</code>, <code>red</code>, <code>grey</code>"
    )

    help_photo = await _pick_random_photo(client, "ABOUT", "START_PHOTO")
    await _smooth_edit_styled(query, caption, api_buttons, fallback_buttons, help_photo)


@Client.on_callback_query(filters.regex("^channels_menu$"))
async def channels_menu(client: Client, query: CallbackQuery):
    api_buttons = [
        [
            api_btn("‹ ʙᴀᴄᴋ", callback_data="home", style="primary"),
            api_btn("✕ ᴄʟᴏsᴇ ɪᴛ", callback_data="close", style="danger"),
        ],
    ]

    fallback_buttons = [
        [
            InlineKeyboardButton("‹ ʙᴀᴄᴋ", callback_data="home"),
            InlineKeyboardButton("✕ ᴄʟᴏsᴇ ɪᴛ", callback_data="close"),
        ],
    ]

    caption = (
        "<b>❖ ᴏꜰꜰɪᴄɪᴀʟ ᴄʜᴀɴɴᴇʟs &amp; ᴜᴘᴅᴀᴛᴇs</b>\n\n"
        "<blockquote>"
        "◈ sᴛᴀʏ ᴄᴏɴɴᴇᴄᴛᴇᴅ ꜰᴏʀ ᴘᴏsᴛ ᴇᴅɪᴛᴏʀ ᴜᴘᴅᴀᴛᴇs, sᴜᴘᴘᴏʀᴛ &amp; ᴏᴜʀ ᴄᴏᴍᴍᴜɴɪᴛʏ."
        "</blockquote>\n\n"
        "<blockquote expandable>"
        "▸ <b>ᴏꜰꜰɪᴄɪᴀʟ ᴜᴘᴅᴀᴛᴇs:</b> <a href='https://t.me/INSANEAVII'>ᴀxʙɪ ᴏꜰꜰɪᴄɪᴀʟ</a>\n"
        "▸ <b>ᴍᴀɴʜᴡᴀ ʜᴜʙ:</b> <a href='https://t.me/MANHWAFLIXHUB'>ᴍᴀɴʜᴡᴀ ꜰʟɪx</a>\n"
        "▸ <b>ᴅᴇᴠᴇʟᴏᴘᴇʀ:</b> <a href='https://t.me/PROAXBI'>@ᴘʀᴏᴀxʙɪ</a>"
        "</blockquote>"
    )

    channels_photo = await _pick_random_photo(client, "HOME", "START_PHOTO")
    await _smooth_edit_styled(query, caption, api_buttons, fallback_buttons, channels_photo)


@Client.on_callback_query(filters.regex("^about$"))
async def about(client: Client, query: CallbackQuery):
    buttons = [
        [InlineKeyboardButton("‹ ʙᴀᴄᴋ", callback_data="home")],
        [InlineKeyboardButton("✕ ᴄʟᴏsᴇ", callback_data="close")],
    ]

    template = client.messages.get("ABOUT") or MESSAGES.get("ABOUT") or _DEFAULT_ABOUT_TEXT
    user = query.from_user
    first_name = user.first_name or "there"
    about_text = (
        template
        .replace("{owner_id}", str(client.owner))
        .replace("{bot_username}", str(client.username))
        .replace("{first}", first_name)
        .replace("{last}", user.last_name or "")
        .replace("{username}", f"@{user.username}" if user.username else first_name)
        .replace("{mention}", user.mention)
        .replace("{id}", str(user.id))
    )

    about_photo = await _pick_random_photo(client, "ABOUT", "ABOUT_PHOTO")

    if about_photo:
        await client.send_photo(
            chat_id=query.message.chat.id,
            photo=about_photo,
            caption=about_text,
            reply_markup=InlineKeyboardMarkup(buttons),
        )
        await asyncio.sleep(0.3)
        try:
            await query.message.delete()
        except Exception:
            pass
    else:
        await query.message.edit_text(
            text=about_text,
            reply_markup=InlineKeyboardMarkup(buttons),
        )


@Client.on_callback_query(filters.regex("^close$"))
async def close(client: Client, query: CallbackQuery):
    await query.message.delete()
    try:
        await query.message.reply_to_message.delete()
    except Exception:
        pass


@Client.on_message(filters.command("ban") & filters.private)
async def ban(client: Client, message: Message):
    if message.from_user.id not in client.admins:
        return await message.reply(client.reply_text or _DEFAULT_REPLY_TEXT)
    try:
        user_ids = message.text.split(maxsplit=1)[1]
        c = 0
        for user_id in user_ids.split():
            user_id = int(user_id)
            c += 1
            if user_id in client.admins:
                continue
            if not await client.mongodb.present_user(user_id):
                await client.mongodb.add_user(user_id, True)
            else:
                await client.mongodb.ban_user(user_id)
        return await message.reply(f"__{c} users have been banned!__")
    except Exception as e:
        return await message.reply(f"**Error:** `{e}`")


@Client.on_message(filters.command("unban") & filters.private)
async def unban(client: Client, message: Message):
    if message.from_user.id not in client.admins:
        return await message.reply(client.reply_text or _DEFAULT_REPLY_TEXT)
    try:
        user_ids = message.text.split(maxsplit=1)[1]
        c = 0
        for user_id in user_ids.split():
            user_id = int(user_id)
            c += 1
            if user_id in client.admins:
                continue
            if not await client.mongodb.present_user(user_id):
                await client.mongodb.add_user(user_id)
            else:
                await client.mongodb.unban_user(user_id)
        return await message.reply(f"__{c} users have been unbanned!__")
    except Exception as e:
        return await message.reply(f"**Error:** `{e}`")


@Client.on_message(filters.command("cleanupusers") & filters.private)
async def cleanup_users_command(client: Client, message: Message):
    if message.from_user.id not in client.admins:
        return await message.reply(client.reply_text or _DEFAULT_REPLY_TEXT)

    removed = await client.mongodb.cleanup_corrupt_users()
    await message.reply(f"**✓ ᴄʟᴇᴀɴᴜᴘ ᴅᴏɴᴇ!**\n\n›› ʀᴇᴍᴏᴠᴇᴅ `{removed}` ᴄᴏʀʀᴜᴘᴛ ᴇɴᴛʀɪᴇs")