import html

from pyrogram import Client, filters
from pyrogram.errors.pyromod import ListenerTimeout
from pyrogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup

from config import OWNER_ID, MESSAGES

_SAFE_DEFAULTS = {
    "START": (
        "<blockquote>✦ ʜᴇʏ {username}</blockquote>\n\n"
        "◈ ᴇᴅɪᴛ ᴀɴʏ ᴄʜᴀɴɴᴇʟ ᴘᴏsᴛ — ᴛᴇxᴛ, ᴄᴀᴘᴛɪᴏɴ, ʙᴀɴɴᴇʀ &amp; ɪɴʟɪɴᴇ ʙᴜᴛᴛᴏɴs.\n"
        "› ꜰᴏʀᴡᴀʀᴅ ᴀ ᴄʜᴀɴɴᴇʟ ᴘᴏsᴛ ᴏʀ sᴇɴᴅ /edit ᴛᴏ ɢᴇᴛ sᴛᴀʀᴛᴇᴅ."
    ),
    "FSUB": (
        "<blockquote>✦ ᴀᴄᴄᴇss ʟᴏᴄᴋᴇᴅ</blockquote>\n\n"
        "› ᴊᴏɪɴ ᴛʜᴇ ᴄʜᴀɴɴᴇʟs ʙᴇʟᴏᴡ ᴛᴏ ᴜsᴇ ᴛʜᴇ ᴘᴏsᴛ ᴇᴅɪᴛᴏʀ."
    ),
    "ABOUT": (
        "<b>›› ɴᴀᴍᴇ :</b> ᴀxʙɪ ᴘᴏsᴛ ᴇᴅɪᴛᴏʀ ʙᴏᴛ\n"
        "<b>›› ʟᴀɴɢᴜᴀɢᴇ :</b> <a href='https://docs.python.org/3/'>ᴘʏᴛʜᴏɴ 3</a>\n"
        "<b>›› ʟɪʙʀᴀʀʏ :</b> <a href='https://docs.pyrogram.org/'>ᴘʏʀᴏɢʀᴀᴍ ᴠ2</a>\n"
        "<b>›› ᴅᴀᴛᴀʙᴀsᴇ :</b> <a href='https://www.mongodb.com/docs/'>ᴍᴏɴɢᴏᴅʙ</a>"
    ),
    "REPLY": "<b>› ꜰᴏʀᴡᴀʀᴅ ᴀ ᴄʜᴀɴɴᴇʟ ᴘᴏsᴛ ᴏʀ sᴇɴᴅ /edit ᴛᴏ ʙᴇɢɪɴ.</b>",
}


def _get_default(key: str) -> str:
    return MESSAGES.get(key) or _SAFE_DEFAULTS[key]


def _preview(val: str, limit: int = 180) -> str:
    text = (val or "").strip()
    if not text:
        return "Empty (using default)"
    if len(text) > limit:
        text = text[:limit] + "..."
    return html.escape(text)


async def texts(client, query: CallbackQuery):
    start_val = client.messages.get("START") or _get_default("START")
    fsub_val = client.messages.get("FSUB") or _get_default("FSUB")
    about_val = client.messages.get("ABOUT") or _get_default("ABOUT")
    reply_val = client.reply_text or client.messages.get("REPLY") or _get_default("REPLY")

    msg = (
        "<blockquote>✦ ᴛᴇxᴛ ᴄᴏɴꜰɪɢᴜʀᴀᴛɪᴏɴ</blockquote>\n\n"
        f"<b>sᴛᴀʀᴛ ᴍᴇssᴀɢᴇ:</b>\n<pre>{_preview(start_val)}</pre>\n"
        f"<b>ꜰᴏʀᴄᴇ sᴜʙ ᴍᴇssᴀɢᴇ:</b>\n<pre>{_preview(fsub_val)}</pre>\n"
        f"<b>ᴀʙᴏᴜᴛ ᴍᴇssᴀɢᴇ:</b>\n<pre>{_preview(about_val)}</pre>\n"
        f"<b>ʀᴇᴘʟʏ ᴍᴇssᴀɢᴇ:</b>\n<pre>{_preview(reply_val)}</pre>"
    )
    reply_markup = InlineKeyboardMarkup([
        [InlineKeyboardButton("ꜱᴛᴀʀᴛ ᴛᴇxᴛ", "start_txt"), InlineKeyboardButton("ꜰꜱᴜʙ ᴛᴇxᴛ", "fsub_txt")],
        [InlineKeyboardButton("ʀᴇᴘʟʏ ᴛᴇxᴛ", "reply_txt"), InlineKeyboardButton("ᴀʙᴏᴜᴛ ᴛᴇxᴛ", "about_txt")],
        [InlineKeyboardButton("‹ ʙᴀᴄᴋ", "settings")],
    ])
    await query.message.edit_text(msg, reply_markup=reply_markup)


async def _edit_text_setting(client: Client, query: CallbackQuery, key: str, label: str):
    if query.from_user.id not in client.admins and query.from_user.id != OWNER_ID:
        return await query.answer("✗ ᴏɴʟʏ ᴀᴅᴍɪɴs ᴄᴀɴ ᴜsᴇ ᴛʜɪs!", show_alert=True)

    await query.answer()
    prompt = (
        f"<blockquote>✦ ᴇᴅɪᴛ {label}</blockquote>\n\n"
        "› sᴇɴᴅ ᴛʜᴇ ɴᴇᴡ ᴛᴇxᴛ ɪɴ 60 sᴇᴄᴏɴᴅs (ʜᴛᴍʟ sᴜᴘᴘᴏʀᴛᴇᴅ).\n"
        "› sᴇɴᴅ <code>0</code> ᴛᴏ ᴄᴀɴᴄᴇʟ.\n"
        "› sᴇɴᴅ <code>default</code> ᴛᴏ ʀᴇsᴛᴏʀᴇ ᴅᴇꜰᴀᴜʟᴛ."
    )

    try:
        ask_msg = await client.ask(
            query.from_user.id,
            prompt,
            filters=filters.text,
            timeout=60,
        )
    except ListenerTimeout:
        return await client.send_message(query.from_user.id, f"<b>✗ {label} ᴜᴘᴅᴀᴛᴇ ᴛɪᴍᴇᴅ ᴏᴜᴛ.</b>")
    except Exception as e:
        client.LOGGER(__name__, client.name).warning(f"{key} ask error: {e}")
        return

    raw = (ask_msg.text or "").strip()
    if not raw or raw == "0":
        return await ask_msg.reply(f"<b>› {label} ᴡᴀs ɴᴏᴛ ᴄʜᴀɴɢᴇᴅ.</b>")

    new_value = _get_default(key) if raw.lower() == "default" else raw

    client.messages[key] = new_value
    if key == "REPLY":
        client.reply_text = new_value

    try:
        await client.mongodb.update_message_setting(key, new_value)
    except Exception as db_err:
        client.LOGGER(__name__, client.name).warning(f"Failed to persist {key} text to DB: {db_err}")

    try:
        await texts(client, query)
    except Exception as refresh_err:
        client.LOGGER(__name__, client.name).warning(f"{key} panel refresh skipped: {refresh_err}")

    status = "ʀᴇsᴛᴏʀᴇᴅ ᴛᴏ ᴅᴇꜰᴀᴜʟᴛ" if raw.lower() == "default" else "ᴜᴘᴅᴀᴛᴇᴅ"
    await ask_msg.reply(f"<b>✓ {label} {status}!</b>")


@Client.on_callback_query(filters.regex("^start_txt$"))
async def start_txt(client: Client, query: CallbackQuery):
    await _edit_text_setting(client, query, "START", "sᴛᴀʀᴛ ᴛᴇxᴛ")


@Client.on_callback_query(filters.regex("^fsub_txt$"))
async def force_txt(client: Client, query: CallbackQuery):
    await _edit_text_setting(client, query, "FSUB", "ꜰᴏʀᴄᴇ sᴜʙ ᴛᴇxᴛ")


@Client.on_callback_query(filters.regex("^about_txt$"))
async def about_txt(client: Client, query: CallbackQuery):
    await _edit_text_setting(client, query, "ABOUT", "ᴀʙᴏᴜᴛ ᴛᴇxᴛ")


@Client.on_callback_query(filters.regex("^reply_txt$"))
async def reply_txt(client: Client, query: CallbackQuery):
    await _edit_text_setting(client, query, "REPLY", "ʀᴇᴘʟʏ ᴛᴇxᴛ")