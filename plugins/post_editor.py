import re
import time
from urllib.parse import urlparse

from pyrogram import Client, filters
from pyrogram.enums import ChatMemberStatus, ChatType
from pyrogram.types import Message, CallbackQuery

from config import OWNER_ID
from helper.helper_func import force_sub
from helper.bot_api import (
    api_btn,
    send_styled_message,
    edit_styled_text,
    edit_channel_reply_markup,
    edit_channel_text,
    edit_channel_caption,
    edit_channel_media,
)

# In-memory session store per user
# {user_id: {state, chat_id, msg_id, chat_title, is_media, caption, keyboard, panel_msg_id, ts}}
_SESSIONS: dict[int, dict] = {}
_SESSION_TTL = 900  # 15 minutes

_LINK_RE = re.compile(
    r"(?:https?://)?(?:www\.)?(?:t\.me|telegram\.me)/(?:c/(\d+)|([A-Za-z0-9_]{4,}))/(\d+)"
)


def _get_session(user_id: int) -> dict | None:
    session = _SESSIONS.get(user_id)
    if not session:
        return None
    if (time.monotonic() - session["ts"]) > _SESSION_TTL:
        _SESSIONS.pop(user_id, None)
        return None
    session["ts"] = time.monotonic()
    return session


def _new_session(panel_msg_id: int | None = None, state: str = "await_target") -> dict:
    return {
        "state": state,
        "chat_id": None,
        "msg_id": None,
        "chat_title": "",
        "is_media": False,
        "caption": "",
        "keyboard": None,
        "panel_msg_id": panel_msg_id,
        "ts": time.monotonic(),
    }


def _is_valid_url(url: str) -> bool:
    try:
        parsed = urlparse(url.strip())
        return parsed.scheme in ("http", "https", "tg") and bool(parsed.netloc or parsed.path)
    except Exception:
        return False


_COLOR_MAP = {
    "blue": "primary", "primary": "primary",
    "green": "success", "success": "success",
    "red": "danger", "danger": "danger",
    "grey": None, "gray": None, "default": None, "none": None,
}


def _resolve_color(token: str) -> tuple[str | None, bool]:
    key = token.strip().lower()
    if key in _COLOR_MAP:
        return _COLOR_MAP[key], True
    return None, False


def _parse_buttons_input(raw_text: str) -> tuple[list[list[dict]] | None, str]:
    """
    Format:
      Single button   : Label - https://example.com
      With color      : Label - https://example.com - green
      Same row        : Btn 1 - https://a.com | Btn 2 - https://b.com - green
      New row         : Next line
      Colors          : blue/primary (default), green/success, red/danger, grey/default
    """
    keyboard = []
    lines = [ln.strip() for ln in raw_text.splitlines() if ln.strip()]
    if not lines:
        return None, "ɴᴏ ʙᴜᴛᴛᴏɴ ʟɪɴᴇs ꜰᴏᴜɴᴅ."

    for line_no, line in enumerate(lines, start=1):
        row = []
        parts = [p.strip() for p in line.split("|") if p.strip()]
        for part in parts:
            pieces = [p.strip() for p in part.split(" - ")]
            style = "primary"
            if len(pieces) >= 3:
                color_style, matched = _resolve_color(pieces[-1])
                if matched:
                    style = color_style
                    pieces = pieces[:-1]
            remainder = " - ".join(pieces)
            if " - " not in remainder:
                return None, f"ɪɴᴠᴀʟɪᴅ ꜰᴏʀᴍᴀᴛ ᴏɴ ʟɪɴᴇ {line_no}. ᴜsᴇ: <code>ᴛᴇxᴛ - https://ʟɪɴᴋ - ᴄᴏʟᴏʀ</code>"
            label, url = remainder.rsplit(" - ", 1)
            label, url = label.strip(), url.strip()
            if not label:
                return None, f"ᴇᴍᴘᴛʏ ʙᴜᴛᴛᴏɴ ʟᴀʙᴇʟ ᴏɴ ʟɪɴᴇ {line_no}."
            if not _is_valid_url(url):
                return None, f"ɪɴᴠᴀʟɪᴅ ᴜʀʟ ᴏɴ ʟɪɴᴇ {line_no}: <code>{url}</code>"
            row.append(api_btn(label, url=url, style=style))
        if row:
            keyboard.append(row)

    return keyboard, ""


def _extract_existing_keyboard(msg: Message) -> list[list[dict]] | None:
    if not msg or not msg.reply_markup or not getattr(msg.reply_markup, "inline_keyboard", None):
        return None
    rows = []
    for row in msg.reply_markup.inline_keyboard:
        new_row = []
        for btn in row:
            if btn.url:
                new_row.append(api_btn(btn.text, url=btn.url, style="primary"))
            elif btn.callback_data:
                new_row.append(api_btn(btn.text, callback_data=btn.callback_data, style="primary"))
        if new_row:
            rows.append(new_row)
    return rows or None


def _panel_text(session: dict, status: str = "") -> str:
    post_type = "ᴍᴇᴅɪᴀ ᴘᴏsᴛ" if session["is_media"] else "ᴛᴇxᴛ ᴘᴏsᴛ"
    body = (
        "<b>◈ ᴘᴏsᴛ ᴇᴅɪᴛᴏʀ ᴘᴀɴᴇʟ</b>\n\n"
        "<blockquote>"
        f"› <b>ᴄʜᴀɴɴᴇʟ :</b> {session['chat_title']}\n"
        f"› <b>ᴘᴏsᴛ ɪᴅ :</b> <code>{session['msg_id']}</code>\n"
        f"› <b>ᴛʏᴘᴇ :</b> {post_type}"
        "</blockquote>\n\n"
        "<b>❖ ʙᴜᴛᴛᴏɴ ꜰᴏʀᴍᴀᴛ ɢᴜɪᴅᴇ</b>\n"
        "<blockquote>"
        "› <b>sɪɴɢʟᴇ :</b> <code>Text - https://link</code>\n"
        "› <b>sᴀᴍᴇ ʀᴏᴡ :</b> <code>Btn 1 - https://a.com | Btn 2 - https://b.com</code>\n"
        "› <b>ɴᴇᴡ ʀᴏᴡ :</b> ᴘᴜᴛ ᴏɴ ᴀ ɴᴇᴡ ʟɪɴᴇ\n"
        "› <b>ᴄᴏʟᴏʀs :</b> <code>Text - https://link - green</code>\n"
        "  (<code>blue</code>, <code>green</code>, <code>red</code>, <code>grey</code>)"
        "</blockquote>"
    )
    if status:
        body += f"\n\n<b>✦ sᴛᴀᴛᴜs :</b> {status}"
    return body


def _panel_keyboard() -> list[list[dict]]:
    return [
        [
            api_btn("◈ ᴇᴅɪᴛ ᴛᴇxᴛ / ᴄᴀᴘᴛɪᴏɴ", callback_data="pe:text", style="primary"),
            api_btn("❖ ᴇᴅɪᴛ ʙᴜᴛᴛᴏɴs", callback_data="pe:btns", style="primary"),
        ],
        [
            api_btn("◎ ᴄʜᴀɴɢᴇ ʙᴀɴɴᴇʀ", callback_data="pe:banner", style="primary"),
            api_btn("✕ ᴄʟᴇᴀʀ ʙᴜᴛᴛᴏɴs", callback_data="pe:clear_btns", style="danger"),
        ],
        [
            api_btn("↻ ᴄʜᴀɴɢᴇ ᴘᴏsᴛ", callback_data="pe:reselect", style="primary"),
            api_btn("✕ ᴄʟᴏsᴇ", callback_data="pe:close", style="danger"),
        ],
    ]


async def _verify_permissions(client: Client, chat_id: int | str, user_id: int) -> tuple[bool, int | None, str, str]:
    try:
        chat = await client.get_chat(chat_id)
    except Exception:
        return False, None, "", "ᴄᴀɴɴᴏᴛ ᴀᴄᴄᴇss ᴄʜᴀɴɴᴇʟ. ᴀᴅᴅ ᴛʜᴇ ʙᴏᴛ ᴀs ᴀᴅᴍɪɴ ꜰɪʀsᴛ."

    if chat.type != ChatType.CHANNEL:
        return False, None, "", "ᴏɴʟʏ <b>ᴄʜᴀɴɴᴇʟ ᴘᴏsᴛs</b> ᴀʀᴇ sᴜᴘᴘᴏʀᴛᴇᴅ."

    try:
        bot_member = await client.get_chat_member(chat.id, "me")
        if bot_member.status != ChatMemberStatus.ADMINISTRATOR:
            return False, None, "", "ʙᴏᴛ ᴍᴜsᴛ ʙᴇ ᴀɴ <b>ᴀᴅᴍɪɴɪsᴛʀᴀᴛᴏʀ</b> ɪɴ ᴛʜɪs ᴄʜᴀɴɴᴇʟ."
        if not (bot_member.privileges and bot_member.privileges.can_edit_messages):
            return False, None, "", "ʙᴏᴛ ʟᴀᴄᴋs <b>ᴇᴅɪᴛ ᴍᴇssᴀɢᴇs</b> ᴘᴇʀᴍɪssɪᴏɴ."
    except Exception:
        return False, None, "", "ꜰᴀɪʟᴇᴅ ᴛᴏ ᴠᴇʀɪꜰʏ ʙᴏᴛ ᴘᴇʀᴍɪssɪᴏɴs."

    bot_admins = getattr(client, "admins", [])
    if user_id != OWNER_ID and user_id not in bot_admins:
        try:
            user_member = await client.get_chat_member(chat.id, user_id)
            is_owner = user_member.status == ChatMemberStatus.OWNER
            is_edit_admin = (
                user_member.status == ChatMemberStatus.ADMINISTRATOR
                and user_member.privileges
                and user_member.privileges.can_edit_messages
            )
            if not (is_owner or is_edit_admin):
                return False, None, "", "ʏᴏᴜ ᴍᴜsᴛ ʙᴇ ᴛʜᴇ <b>ᴏᴡɴᴇʀ</b> ᴏʀ <b>ᴇᴅɪᴛ-ᴀᴅᴍɪɴ</b> ᴏꜰ ᴛʜɪs ᴄʜᴀɴɴᴇʟ."
        except Exception:
            return False, None, "", "ᴄᴏᴜʟᴅ ɴᴏᴛ ᴠᴇʀɪꜰʏ ʏᴏᴜʀ ᴀᴅᴍɪɴ sᴛᴀᴛᴜs ɪɴ ᴛʜɪs ᴄʜᴀɴɴᴇʟ."

    return True, chat.id, (chat.title or str(chat.id)), ""


async def _resolve_target(message: Message) -> tuple[int | str | None, int | None, str]:
    if message.forward_from_chat and message.forward_from_message_id:
        return message.forward_from_chat.id, message.forward_from_message_id, ""

    if message.forward_sender_name or message.forward_date:
        return None, None, "ꜰᴏʀᴡᴀʀᴅ ʜᴇᴀᴅᴇʀs ᴀʀᴇ ʜɪᴅᴅᴇɴ. sᴇɴᴅ ᴛʜᴇ <b>ᴛ.ᴍᴇ ᴘᴏsᴛ ʟɪɴᴋ</b> ɪɴsᴛᴇᴀᴅ."

    text = (message.text or message.caption or "").strip()
    match = _LINK_RE.search(text)
    if match:
        private_id, username, msg_id = match.groups()
        chat_id = int(f"-100{private_id}") if private_id else username
        return chat_id, int(msg_id), ""

    return None, None, "ꜰᴏʀᴡᴀʀᴅ ᴀ <b>ᴄʜᴀɴɴᴇʟ ᴘᴏsᴛ</b> ᴏʀ sᴇɴᴅ ᴀ <b>ᴛ.ᴍᴇ ᴘᴏsᴛ ʟɪɴᴋ</b>."


async def _refresh_panel(chat_id: int, session: dict, status: str = ""):
    text = _panel_text(session, status=status)
    kb = _panel_keyboard()
    panel_id = session.get("panel_msg_id")
    if panel_id:
        ok = await edit_styled_text(chat_id, panel_id, text, kb)
        if ok:
            return
    sent = await send_styled_message(chat_id, text, kb)
    if sent and isinstance(sent, dict) and sent.get("result"):
        session["panel_msg_id"] = sent["result"]["message_id"]


async def _lock_target_post(client: Client, message: Message, session: dict) -> bool:
    user_id = message.from_user.id
    raw_chat_id, msg_id, err = await _resolve_target(message)
    if err:
        await message.reply(f"<b>✕ {err}</b>")
        return False

    ok, chat_id, chat_title, perm_err = await _verify_permissions(client, raw_chat_id, user_id)
    if not ok:
        await message.reply(f"<b>✕ {perm_err}</b>")
        return False

    try:
        target_msg = await client.get_messages(chat_id, msg_id)
        if not target_msg or target_msg.empty:
            await message.reply("<b>✕ ᴘᴏsᴛ ɴᴏᴛ ꜰᴏᴜɴᴅ ɪɴ ᴛʜɪs ᴄʜᴀɴɴᴇʟ.</b>")
            return False
    except Exception as e:
        await message.reply(f"<b>✕ ᴄᴏᴜʟᴅ ɴᴏᴛ ꜰᴇᴛᴄʜ ᴘᴏsᴛ:</b> <code>{e}</code>")
        return False

    session.update({
        "state": "ready",
        "chat_id": chat_id,
        "msg_id": msg_id,
        "chat_title": chat_title,
        "is_media": bool(target_msg.media),
        "caption": target_msg.caption.html if target_msg.caption else "",
        "keyboard": _extract_existing_keyboard(target_msg),
    })
    await _refresh_panel(message.chat.id, session, status="ᴘᴏsᴛ ʟᴏᴄᴋᴇᴅ & ʀᴇᴀᴅʏ.")
    return True


@Client.on_message(filters.command("edit") & filters.private)
@force_sub
async def edit_command(client: Client, message: Message):
    user_id = message.from_user.id
    _SESSIONS[user_id] = _new_session()

    prompt_text = (
        "<b>◈ ᴘᴏsᴛ ᴇᴅɪᴛᴏʀ</b>\n\n"
        "<blockquote>"
        "› ꜰᴏʀᴡᴀʀᴅ ᴀɴʏ <b>ᴄʜᴀɴɴᴇʟ ᴘᴏsᴛ</b> (ᴘᴜʙʟɪᴄ ᴏʀ ᴘʀɪᴠᴀᴛᴇ)\n"
        "› ᴏʀ sᴇɴᴅ ᴛʜᴇ <b>ᴛ.ᴍᴇ ᴘᴏsᴛ ʟɪɴᴋ</b>\n\n"
        "✦ ᴍᴀᴋᴇ sᴜʀᴇ ᴛʜᴇ ʙᴏᴛ ɪs ᴀᴅᴍɪɴ ᴡɪᴛʜ <b>ᴇᴅɪᴛ ᴍᴇssᴀɢᴇs</b> ʀɪɢʜᴛs."
        "</blockquote>"
    )
    kb = [[api_btn("✕ ᴄᴀɴᴄᴇʟ", callback_data="pe:close", style="danger")]]
    sent = await send_styled_message(message.chat.id, prompt_text, kb)
    if sent and isinstance(sent, dict) and sent.get("result"):
        _SESSIONS[user_id]["panel_msg_id"] = sent["result"]["message_id"]


@Client.on_message(filters.command("cancel") & filters.private)
async def cancel_editor_command(client: Client, message: Message):
    user_id = message.from_user.id
    if _SESSIONS.pop(user_id, None):
        await send_styled_message(
            message.chat.id,
            "<b>✕ ᴇᴅɪᴛᴏʀ sᴇssɪᴏɴ ᴄᴀɴᴄᴇʟʟᴇᴅ.</b>",
            [[api_btn("↻ ᴇᴅɪᴛ ɴᴇᴡ ᴘᴏsᴛ", callback_data="pe:reselect", style="primary")]],
        )
    else:
        await message.reply("<b>› ɴᴏ ᴀᴄᴛɪᴠᴇ ᴇᴅɪᴛᴏʀ sᴇssɪᴏɴ.</b>")


@Client.on_callback_query(filters.regex(r"^pe:"))
async def post_editor_callbacks(client: Client, query: CallbackQuery):
    user_id = query.from_user.id
    action = query.data.split(":", 1)[1]

    if action == "close":
        _SESSIONS.pop(user_id, None)
        await query.answer("Closed")
        try:
            await query.message.delete()
        except Exception:
            pass
        return

    if action == "reselect":
        _SESSIONS[user_id] = _new_session(panel_msg_id=query.message.id)
        await query.answer()
        await edit_styled_text(
            query.message.chat.id,
            query.message.id,
            (
                "<b>◈ ᴘᴏsᴛ ᴇᴅɪᴛᴏʀ</b>\n\n"
                "<blockquote>› ꜰᴏʀᴡᴀʀᴅ ᴀ <b>ᴄʜᴀɴɴᴇʟ ᴘᴏsᴛ</b> ᴏʀ sᴇɴᴅ ɪᴛs <b>ᴛ.ᴍᴇ ʟɪɴᴋ</b>.</blockquote>"
            ),
            [[api_btn("✕ ᴄᴀɴᴄᴇʟ", callback_data="pe:close", style="danger")]],
        )
        return

    session = _get_session(user_id)
    if not session or not session.get("chat_id"):
        await query.answer("Session expired. Forward a post or send /edit.", show_alert=True)
        return

    session["panel_msg_id"] = query.message.id

    if action == "text":
        session["state"] = "await_text"
        await query.answer()
        await edit_styled_text(
            query.message.chat.id,
            query.message.id,
            (
                "<b>◈ ᴇᴅɪᴛ ᴛᴇxᴛ / ᴄᴀᴘᴛɪᴏɴ</b>\n\n"
                "<blockquote>"
                "› sᴇɴᴅ ᴛʜᴇ ɴᴇᴡ ᴛᴇxᴛ ᴏʀ ᴄᴀᴘᴛɪᴏɴ.\n"
                "› ʜᴛᴍʟ ꜰᴏʀᴍᴀᴛᴛɪɴɢ ɪs sᴜᴘᴘᴏʀᴛᴇᴅ.\n"
                "› ᴇxɪsᴛɪɴɢ ʙᴜᴛᴛᴏɴs ᴡɪʟʟ ʙᴇ ᴘʀᴇsᴇʀᴠᴇᴅ."
                "</blockquote>"
            ),
            [[api_btn("↻ ʙᴀᴄᴋ", callback_data="pe:back", style="primary")]],
        )

    elif action == "btns":
        session["state"] = "await_btns"
        await query.answer()
        await edit_styled_text(
            query.message.chat.id,
            query.message.id,
            (
                "<b>❖ ᴇᴅɪᴛ ɪɴʟɪɴᴇ ʙᴜᴛᴛᴏɴs</b>\n\n"
                "<blockquote>"
                "› <b>sɪɴɢʟᴇ ʙᴜᴛᴛᴏɴ :</b>\n"
                "<code>Watch Now - https://example.com</code>\n\n"
                "› <b>sᴀᴍᴇ ʀᴏᴡ (ᴜsᴇ |) :</b>\n"
                "<code>Btn 1 - https://a.com | Btn 2 - https://b.com</code>\n\n"
                "› <b>ɴᴇᴡ ʀᴏᴡ :</b> ᴘᴜᴛ ᴏɴ ᴀ ɴᴇᴡ ʟɪɴᴇ.\n\n"
                "› <b>ᴄᴏʟᴏʀ (ᴏᴘᴛɪᴏɴᴀʟ) :</b> ᴀᴅᴅ ᴀꜰᴛᴇʀ ᴛʜᴇ ʟɪɴᴋ\n"
                "<code>Watch Now - https://example.com - green</code>\n"
                "ᴄᴏʟᴏʀs: <code>blue</code> (ᴅᴇꜰᴀᴜʟᴛ), <code>green</code>, <code>red</code>, <code>grey</code>\n\n"
                "› <b>ꜰᴜʟʟ ᴇxᴀᴍᴘʟᴇ :</b>\n"
                "<code>Join - https://t.me/x - blue | Buy - https://shop.com - green</code>"
                "</blockquote>"
            ),
            [[api_btn("↻ ʙᴀᴄᴋ", callback_data="pe:back", style="primary")]],
        )

    elif action == "banner":
        if not session["is_media"]:
            await query.answer("Banner change works only on media posts.", show_alert=True)
            return
        session["state"] = "await_banner"
        await query.answer()
        await edit_styled_text(
            query.message.chat.id,
            query.message.id,
            (
                "<b>◎ ᴄʜᴀɴɢᴇ ʙᴀɴɴᴇʀ / ᴘʜᴏᴛᴏ</b>\n\n"
                "<blockquote>"
                "› sᴇɴᴅ ᴀ <b>ɴᴇᴡ ᴘʜᴏᴛᴏ</b> ᴏʀ ᴀ <b>ᴅɪʀᴇᴄᴛ ɪᴍᴀɢᴇ ᴜʀʟ</b>.\n"
                "› ᴇxɪsᴛɪɴɢ ᴄᴀᴘᴛɪᴏɴ &amp; ʙᴜᴛᴛᴏɴs ᴡɪʟʟ ʙᴇ ᴘʀᴇsᴇʀᴠᴇᴅ."
                "</blockquote>"
            ),
            [[api_btn("↻ ʙᴀᴄᴋ", callback_data="pe:back", style="primary")]],
        )

    elif action == "clear_btns":
        ok, err = await edit_channel_reply_markup(session["chat_id"], session["msg_id"], [])
        if ok:
            session["keyboard"] = None
            await query.answer("Buttons cleared")
            await _refresh_panel(query.message.chat.id, session, status="ᴀʟʟ ʙᴜᴛᴛᴏɴs ʀᴇᴍᴏᴠᴇᴅ.")
        elif "message is not modified" in err.lower():
            await query.answer("No buttons to clear")
            await _refresh_panel(query.message.chat.id, session, status="ᴘᴏsᴛ ᴀʟʀᴇᴀᴅʏ ʜᴀs ɴᴏ ʙᴜᴛᴛᴏɴs.")
        else:
            await query.answer("Failed", show_alert=True)
            await _refresh_panel(query.message.chat.id, session, status=f"ᴇʀʀᴏʀ: <code>{err}</code>")

    elif action == "back":
        session["state"] = "ready"
        await query.answer()
        await _refresh_panel(query.message.chat.id, session)


@Client.on_message(filters.private & ~filters.regex(r"^/"), group=2)
async def post_editor_input_handler(client: Client, message: Message):
    user_id = message.from_user.id
    session = _get_session(user_id)

    is_forwarded_channel_post = bool(
        message.forward_from_chat
        and message.forward_from_chat.type == ChatType.CHANNEL
        and message.forward_from_message_id
    )

    # Auto-lock directly forwarded channel posts even without /edit
    if not session:
        if not is_forwarded_channel_post:
            return
        session = _new_session()
        _SESSIONS[user_id] = session
        await _lock_target_post(client, message, session)
        message.stop_propagation()
        return

    state = session.get("state")

    if state == "ready":
        if is_forwarded_channel_post:
            session["panel_msg_id"] = None
            await _lock_target_post(client, message, session)
            message.stop_propagation()
        return

    # 1. Resolve target channel post
    if state == "await_target":
        await _lock_target_post(client, message, session)
        message.stop_propagation()
        return

    # 2. Edit Text / Caption
    if state == "await_text":
        new_text = message.text.html if message.text else (message.caption.html if message.caption else "")
        if not new_text:
            await message.reply("<b>✕ sᴇɴᴅ ᴠᴀʟɪᴅ ᴛᴇxᴛ ᴏʀ ᴄᴀᴘᴛɪᴏɴ.</b>")
            return

        if session["is_media"]:
            ok, err = await edit_channel_caption(
                session["chat_id"], session["msg_id"], new_text, keyboard=session["keyboard"]
            )
            if ok:
                session["caption"] = new_text
        else:
            ok, err = await edit_channel_text(
                session["chat_id"], session["msg_id"], new_text, keyboard=session["keyboard"]
            )

        session["state"] = "ready"
        if ok:
            await _refresh_panel(message.chat.id, session, status="ᴛᴇxᴛ / ᴄᴀᴘᴛɪᴏɴ ᴜᴘᴅᴀᴛᴇᴅ.")
        elif "message is not modified" in err.lower():
            await _refresh_panel(message.chat.id, session, status="ɴᴏ ᴄʜᴀɴɢᴇs ᴅᴇᴛᴇᴄᴛᴇᴅ.")
        else:
            await _refresh_panel(message.chat.id, session, status=f"ᴇʀʀᴏʀ: <code>{err}</code>")
        message.stop_propagation()
        return

    # 3. Edit Inline Buttons
    if state == "await_btns":
        raw = (message.text or "").strip()
        keyboard, parse_err = _parse_buttons_input(raw)
        if parse_err:
            await message.reply(f"<b>✕ {parse_err}</b>")
            return

        ok, err = await edit_channel_reply_markup(session["chat_id"], session["msg_id"], keyboard)
        session["state"] = "ready"
        if ok:
            session["keyboard"] = keyboard
            await _refresh_panel(message.chat.id, session, status="ʙᴜᴛᴛᴏɴs ᴜᴘᴅᴀᴛᴇᴅ.")
        elif "message is not modified" in err.lower():
            await _refresh_panel(message.chat.id, session, status="ʙᴜᴛᴛᴏɴs ᴀʀᴇ ᴀʟʀᴇᴀᴅʏ ɪᴅᴇɴᴛɪᴄᴀʟ.")
        else:
            await _refresh_panel(message.chat.id, session, status=f"ᴇʀʀᴏʀ: <code>{err}</code>")
        message.stop_propagation()
        return

    # 4. Change Banner / Photo
    if state == "await_banner":
        photo_ref = None
        if message.photo:
            photo_ref = message.photo.file_id
        elif message.text and _is_valid_url(message.text.strip()):
            photo_ref = message.text.strip()

        if not photo_ref:
            await message.reply("<b>✕ sᴇɴᴅ ᴀ ᴘʜᴏᴛᴏ ᴏʀ ᴀ ᴠᴀʟɪᴅ ɪᴍᴀɢᴇ ᴜʀʟ.</b>")
            return

        ok, err = await edit_channel_media(
            session["chat_id"],
            session["msg_id"],
            photo=photo_ref,
            caption=session["caption"],
            keyboard=session["keyboard"],
        )
        session["state"] = "ready"
        if ok:
            await _refresh_panel(message.chat.id, session, status="ʙᴀɴɴᴇʀ ᴜᴘᴅᴀᴛᴇᴅ.")
        elif "message is not modified" in err.lower():
            await _refresh_panel(message.chat.id, session, status="sᴀᴍᴇ ʙᴀɴɴᴇʀ ᴅᴇᴛᴇᴄᴛᴇᴅ.")
        else:
            await _refresh_panel(message.chat.id, session, status=f"ᴇʀʀᴏʀ: <code>{err}</code>")
        message.stop_propagation()
        return