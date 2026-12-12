import html
import re
import time
from urllib.parse import urlparse

from pyrogram import Client, filters
from pyrogram.enums import ChatMemberStatus, ChatType
from pyrogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton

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
    _post_detailed,
)
from helper.scheduler_worker import _send_to_single_channel

# In-memory session store per user
_SESSIONS: dict[int, dict] = {}
_SESSION_TTL = 900  # 15 minutes
_MAX_CAPTION_LEN = 1024

_LINK_RE = re.compile(
    r"(?:https?://)?(?:www\.)?(?:t\.me|telegram\.me)/(?:c/(\d+)|([A-Za-z0-9_]{4,}))/(\d+)"
)

_COLOR_MAP = {
    "blue": "primary", "primary": "primary",
    "green": "success", "success": "success",
    "red": "danger", "danger": "danger",
    "grey": None, "gray": None, "default": None, "none": None,
}

_BUTTON_GUIDE_HTML = (
    "<b>❖ ʙᴜᴛᴛᴏɴ ꜰᴏʀᴍᴀᴛ ɢᴜɪᴅᴇ</b>\n\n"
    "<blockquote><b>1. sɪɴɢʟᴇ ʙᴜᴛᴛᴏɴ</b></blockquote>\n"
    "<code>Watch Now - https://example.com</code>\n\n"
    "<blockquote><b>2. sᴀᴍᴇ ʀᴏᴡ (ᴜsᴇ |)</b></blockquote>\n"
    "<code>Btn 1 - https://a.com | Btn 2 - https://b.com</code>\n\n"
    "<blockquote><b>3. ɴᴇᴡ ʀᴏᴡ</b></blockquote>\n"
    "Put each row on a new line:\n"
    "<code>Row 1 - https://a.com</code>\n"
    "<code>Row 2 - https://b.com</code>\n\n"
    "<blockquote><b>4. ʙᴜᴛᴛᴏɴ ᴄᴏʟᴏʀs (ᴏᴘᴛɪᴏɴᴀʟ)</b></blockquote>\n"
    "Add <code>- color</code> at the end (<code>blue</code>, <code>green</code>, <code>red</code>, <code>grey</code>):\n"
    "<code>Join - https://t.me/x - green</code>"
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


def _new_session(
    panel_msg_id: int | None = None,
    state: str = "await_target",
    mode: str = "live",
) -> dict:
    return {
        "mode": mode,  # "live" | "draft"
        "state": state,
        "chat_id": None,
        "msg_id": None,
        "chat_title": "",
        "is_media": False,
        "media_type": None,
        "media_file_id": None,
        "text": "",
        "caption": "",
        "keyboard": None,
        "pending": None,
        "pending_publish": None,  # {"chat_id": int, "title": str, "purpose": "publish"|"schedule"}
        "repost_draft": None,
        "panel_msg_id": panel_msg_id,
        "ts": time.monotonic(),
    }


def _is_valid_url(url: str) -> bool:
    try:
        parsed = urlparse(url.strip())
        return parsed.scheme in ("http", "https", "tg") and bool(parsed.netloc or parsed.path)
    except Exception:
        return False


def _resolve_color(token: str) -> tuple[str | None, bool]:
    key = token.strip().lower()
    if key in _COLOR_MAP:
        return _COLOR_MAP[key], True
    return None, False


def _parse_buttons_input(raw_text: str) -> tuple[list[list[dict]] | None, str]:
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
                return None, f"ɪɴᴠᴀʟɪᴅ ꜰᴏʀᴍᴀᴛ ᴏɴ ʟɪɴᴇ {line_no}. ᴜsᴇ: <code>Text - https://link</code>"
            label, url = remainder.rsplit(" - ", 1)
            label, url = label.strip(), url.strip()
            if not label:
                return None, f"ᴇᴍᴘᴛʏ ʙᴜᴛᴛᴏɴ ʟᴀʙᴇʟ ᴏɴ ʟɪɴᴇ {line_no}."
            if not _is_valid_url(url):
                return None, f"ɪɴᴠᴀʟɪᴅ ᴜʀʟ ᴏɴ ʟɪɴᴇ {line_no}: <code>{html.escape(url)}</code>"
            row.append(api_btn(label, url=url, style=style))
        if row:
            keyboard.append(row)

    return keyboard, ""


def _to_pyrogram_markup(keyboard: list[list[dict]] | None) -> InlineKeyboardMarkup | None:
    if not keyboard:
        return None
    rows = []
    for row in keyboard:
        pyro_row = []
        for btn in row:
            if btn.get("url"):
                pyro_row.append(InlineKeyboardButton(btn["text"], url=btn["url"]))
            elif btn.get("callback_data"):
                pyro_row.append(InlineKeyboardButton(btn["text"], callback_data=btn["callback_data"]))
        if pyro_row:
            rows.append(pyro_row)
    return InlineKeyboardMarkup(rows) if rows else None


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


def _extract_media_info(msg: Message) -> tuple[str | None, str | None]:
    if not msg:
        return None, None
    if msg.photo:
        return "photo", msg.photo.file_id
    if msg.video:
        return "video", msg.video.file_id
    if msg.document:
        return "document", msg.document.file_id
    return None, None


def _get_forward_channel_info(message: Message) -> tuple[int | None, int | None]:
    """Modern Pyrogram 2.3+ forward_origin extractor with legacy fallback."""
    origin = getattr(message, "forward_origin", None)
    if origin is not None:
        chat = getattr(origin, "chat", None)
        mid = getattr(origin, "message_id", None)
        if chat and getattr(chat, "type", None) == ChatType.CHANNEL and mid:
            return chat.id, mid
    fwd_chat = getattr(message, "forward_from_chat", None)
    fwd_mid = getattr(message, "forward_from_message_id", None)
    if fwd_chat and getattr(fwd_chat, "type", None) == ChatType.CHANNEL and fwd_mid:
        return fwd_chat.id, fwd_mid
    return None, None


def _safe_preview(raw_html: str, limit: int = 220) -> str:
    plain = re.sub(r"<[^>]+>", "", raw_html or "").strip()
    if len(plain) > limit:
        plain = plain[:limit] + "..."
    return html.escape(plain) if plain else "(empty)"


def _format_edit_error(err: str) -> str:
    low = (err or "").lower()
    if "message_id_invalid" in low:
        return (
            "ᴛᴇʟᴇɢʀᴀᴍ ʙʟᴏᴄᴋᴇᴅ ɪɴ-ᴘʟᴀᴄᴇ ᴇᴅɪᴛ (<code>MESSAGE_ID_INVALID</code>). "
            "ᴘᴏsᴛs sᴇɴᴛ ʙʏ ᴀɴᴏᴛʜᴇʀ ʙᴏᴛ ᴄᴀɴɴᴏᴛ ʙᴇ ᴇᴅɪᴛᴇᴅ ᴅɪʀᴇᴄᴛʟʏ — "
            "ᴜsᴇ <b>↻ ʀᴇᴘᴏsᴛ &amp; ʀᴇᴘʟᴀᴄᴇ</b> ʙᴇʟᴏᴡ."
        )
    return f"ᴇʀʀᴏʀ: <code>{html.escape(err)}</code>"


def _panel_text(session: dict, status: str = "") -> str:
    post_type = "ᴍᴇᴅɪᴀ ᴘᴏsᴛ" if session["is_media"] else "ᴛᴇxᴛ ᴘᴏsᴛ"
    btn_count = sum(len(r) for r in (session.get("keyboard") or []))

    if session.get("mode") == "draft":
        header_block = (
            "<b>◈ ᴅʀᴀꜰᴛ ᴇᴅɪᴛᴏʀ ᴘᴀɴᴇʟ</b>\n\n"
            "<blockquote>"
            "› <b>ᴍᴏᴅᴇ :</b> ɴᴇᴡ ᴅʀᴀꜰᴛ (ᴜɴᴘᴜʙʟɪsʜᴇᴅ)\n"
            f"› <b>ᴛʏᴘᴇ :</b> {post_type} | <b>ʙᴜᴛᴛᴏɴs :</b> {btn_count}\n"
            f"› <b>ᴄᴀᴘᴛɪᴏɴ :</b> <code>{_safe_preview(session.get('caption') or session.get('text'), 120)}</code>"
            "</blockquote>\n\n"
        )
    else:
        header_block = (
            "<b>◈ ᴘᴏsᴛ ᴇᴅɪᴛᴏʀ ᴘᴀɴᴇʟ</b>\n\n"
            "<blockquote>"
            f"› <b>ᴄʜᴀɴɴᴇʟ :</b> {html.escape(session['chat_title'])}\n"
            f"› <b>ᴘᴏsᴛ ɪᴅ :</b> <code>{session['msg_id']}</code>\n"
            f"› <b>ᴛʏᴘᴇ :</b> {post_type}"
            "</blockquote>\n\n"
        )

    body = f"{header_block}{_BUTTON_GUIDE_HTML}"
    if status:
        body += f"\n\n<b>✦ sᴛᴀᴛᴜs :</b> {status}"
    return body


def _panel_keyboard(session: dict | None = None) -> list[list[dict]]:
    is_draft = bool(session and session.get("mode") == "draft")
    rows = [
        [
            api_btn("◈ ᴇᴅɪᴛ ᴛᴇxᴛ / ᴄᴀᴘᴛɪᴏɴ", callback_data="pe:text", style="primary"),
            api_btn("❖ ᴇᴅɪᴛ ʙᴜᴛᴛᴏɴs", callback_data="pe:btns", style="primary"),
        ],
        [
            api_btn("◎ ᴄʜᴀɴɢᴇ ʙᴀɴɴᴇʀ", callback_data="pe:banner", style="primary"),
            api_btn("✕ ᴄʟᴇᴀʀ ʙᴜᴛᴛᴏɴs", callback_data="pe:clear_btns", style="danger"),
        ],
    ]
    if is_draft:
        rows.append([
            api_btn("🚀 ᴘᴜʙʟɪsʜ ɴᴏᴡ", callback_data="pe:pub_pick", style="success"),
            api_btn("⏰ sᴄʜᴇᴅᴜʟᴇ ᴘᴏsᴛ", callback_data="pe:schedule", style="primary"),
        ])
        rows.append([
            api_btn("👁 ᴘʀᴇᴠɪᴇᴡ ᴘᴏsᴛ", callback_data="pe:preview_draft", style="primary"),
            api_btn("✕ ᴄʟᴏsᴇ", callback_data="pe:close", style="danger"),
        ])
    else:
        rows.append([
            api_btn("⏰ sᴄʜᴇᴅᴜʟᴇ ᴘᴏsᴛ", callback_data="pe:schedule", style="success"),
        ])
        rows.append([
            api_btn("↻ ᴄʜᴀɴɢᴇ ᴘᴏsᴛ", callback_data="pe:reselect", style="primary"),
            api_btn("✕ ᴄʟᴏsᴇ", callback_data="pe:close", style="danger"),
        ])
    return rows


async def _offer_repost_prompt(chat_id: int, msg_id: int, session: dict, err: str):
    text = (
        "<b>⚠ ɪɴ-ᴘʟᴀᴄᴇ ᴇᴅɪᴛ ʙʟᴏᴄᴋᴇᴅ ʙʏ ᴛᴇʟᴇɢʀᴀᴍ</b>\n\n"
        "<blockquote>"
        f"› <b>ᴄʜᴀɴɴᴇʟ :</b> {html.escape(session['chat_title'])}\n"
        f"› <b>ᴘᴏsᴛ ɪᴅ :</b> <code>{session['msg_id']}</code>\n"
        f"› <b>ʀᴇᴀsᴏɴ :</b> <code>{html.escape(err)}</code>\n\n"
        "✦ ᴛᴇʟᴇɢʀᴀᴍ ᴅᴏᴇs ɴᴏᴛ ᴀʟʟᴏᴡ ᴇᴅɪᴛɪɴɢ ᴘᴏsᴛs sᴇɴᴛ ʙʏ ᴀɴᴏᴛʜᴇʀ ʙᴏᴛ.\n"
        "› ᴛᴀᴘ <b>↻ ʀᴇᴘᴏsᴛ &amp; ʀᴇᴘʟᴀᴄᴇ</b> ᴛᴏ ᴘᴜʙʟɪsʜ ᴛʜᴇ ᴜᴘᴅᴀᴛᴇᴅ ᴘᴏsᴛ ꜰʀᴏᴍ ᴛʜɪs ʙᴏᴛ &amp; ᴅᴇʟᴇᴛᴇ ᴛʜᴇ ᴏʟᴅ ᴏɴᴇ."
        "</blockquote>"
    )
    kb = [
        [
            api_btn("↻ ʀᴇᴘᴏsᴛ & ʀᴇᴘʟᴀᴄᴇ", callback_data="pe:repost_replace", style="success"),
            api_btn("‹ ʙᴀᴄᴋ", callback_data="pe:back", style="danger"),
        ]
    ]
    await edit_styled_text(chat_id, msg_id, text, kb)


async def _verify_permissions(
    client: Client,
    chat_id: int | str,
    user_id: int,
    require_post: bool = False,
) -> tuple[bool, int | None, str, str]:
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
        privs = bot_member.privileges
        if require_post and not (privs and privs.can_post_messages):
            return False, None, "", "ʙᴏᴛ ʟᴀᴄᴋs <b>ᴘᴏsᴛ ᴍᴇssᴀɢᴇs</b> ᴘᴇʀᴍɪssɪᴏɴ."
        if not require_post and not (privs and privs.can_edit_messages):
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
                and (user_member.privileges.can_post_messages if require_post else user_member.privileges.can_edit_messages)
            )
            if not (is_owner or is_edit_admin):
                return False, None, "", "ʏᴏᴜ ᴍᴜsᴛ ʙᴇ ᴛʜᴇ <b>ᴏᴡɴᴇʀ</b> ᴏʀ <b>ᴀᴅᴍɪɴ</b> ᴏꜰ ᴛʜɪs ᴄʜᴀɴɴᴇʟ."
        except Exception:
            return False, None, "", "ᴄᴏᴜʟᴅ ɴᴏᴛ ᴠᴇʀɪꜰʏ ʏᴏᴜʀ ᴀᴅᴍɪɴ sᴛᴀᴛᴜs ɪɴ ᴛʜɪs ᴄʜᴀɴɴᴇʟ."

    return True, chat.id, (chat.title or str(chat.id)), ""


async def _resolve_target(message: Message) -> tuple[int | str | None, int | None, str]:
    fwd_chat_id, fwd_msg_id = _get_forward_channel_info(message)
    if fwd_chat_id and fwd_msg_id:
        return fwd_chat_id, fwd_msg_id, ""

    if getattr(message, "forward_origin", None) or getattr(message, "forward_sender_name", None):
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
    kb = _panel_keyboard(session)
    panel_id = session.get("panel_msg_id")
    if panel_id:
        ok = await edit_styled_text(chat_id, panel_id, text, kb)
        if ok:
            return
    sent = await send_styled_message(chat_id, text, kb)
    if sent and isinstance(sent, dict) and sent.get("result"):
        session["panel_msg_id"] = sent["result"]["message_id"]


async def _render_draft_channel_picker(
    client: Client,
    chat_id: int,
    session: dict,
    purpose: str = "publish",
    status: str = "",
):
    saved = await client.mongodb.get_saved_schedule_channels()
    header = "🚀 ᴘᴜʙʟɪsʜ ᴅʀᴀꜰᴛ — sᴇʟᴇᴄᴛ ᴄʜᴀɴɴᴇʟ" if purpose == "publish" else "⏰ sᴄʜᴇᴅᴜʟᴇ ᴅʀᴀꜰᴛ — sᴇʟᴇᴄᴛ ᴄʜᴀɴɴᴇʟ"
    text = (
        f"<b>{header}</b>\n\n"
        "<blockquote>"
        "› ᴄʜᴏᴏsᴇ ᴀ sᴀᴠᴇᴅ ᴄʜᴀɴɴᴇʟ ʙᴇʟᴏᴡ ᴏʀ ᴛᴀᴘ <b>+ ᴀᴅᴅ ᴄʜᴀɴɴᴇʟ</b>."
        "</blockquote>"
    )
    if status:
        text += f"\n\n<b>✦ sᴛᴀᴛᴜs :</b> {status}"

    kb = []
    for cid_str, title in saved.items():
        kb.append([api_btn(f"› {title[:30]}", callback_data=f"pe:pub_sel:{purpose}:{cid_str}", style="primary")])
    kb.append([api_btn("+ ᴀᴅᴅ ᴄʜᴀɴɴᴇʟ (ɪᴅ / @ᴜsᴇʀ / ꜰᴏʀᴡᴀʀᴅ)", callback_data=f"pe:pub_addch:{purpose}", style="primary")])
    kb.append([api_btn("‹ ʙᴀᴄᴋ", callback_data="pe:back", style="danger")])

    panel_id = session.get("panel_msg_id")
    if panel_id and await edit_styled_text(chat_id, panel_id, text, kb):
        return
    sent = await send_styled_message(chat_id, text, kb)
    if sent and isinstance(sent, dict) and sent.get("result"):
        session["panel_msg_id"] = sent["result"]["message_id"]


async def _render_publish_confirm(chat_id: int, session: dict):
    pub = session.get("pending_publish") or {}
    target_title = pub.get("title", str(pub.get("chat_id", "")))
    btn_count = sum(len(r) for r in (session.get("keyboard") or []))
    content = session["caption"] if session["is_media"] else session["text"]

    text = (
        "<b>🚀 ᴄᴏɴꜰɪʀᴍ ᴘᴜʙʟɪsʜ ᴛᴏ ᴄʜᴀɴɴᴇʟ</b>\n\n"
        "<blockquote>"
        f"› <b>ᴛᴀʀɢᴇᴛ :</b> {html.escape(target_title)} (<code>{pub.get('chat_id')}</code>)\n"
        f"› <b>ᴍᴇᴅɪᴀ :</b> {session.get('media_type') or 'ᴛᴇxᴛ ᴏɴʟʏ'} | <b>ʙᴜᴛᴛᴏɴs :</b> {btn_count}\n"
        f"› <b>ᴘʀᴇᴠɪᴇᴡ :</b> <code>{_safe_preview(content, 140)}</code>\n\n"
        "✦ ᴛʜɪs ᴡɪʟʟ ᴘᴜʙʟɪsʜ ᴀ <b>ʟɪᴠᴇ ᴘᴏsᴛ</b> ᴛᴏ ᴛʜᴇ ᴄʜᴀɴɴᴇʟ."
        "</blockquote>"
    )
    kb = [
        [
            api_btn("✓ ᴄᴏɴꜰɪʀᴍ & ᴘᴜʙʟɪsʜ", callback_data="pe:do_publish", style="success"),
            api_btn("✕ ᴄᴀɴᴄᴇʟ", callback_data="pe:back", style="danger"),
        ]
    ]
    panel_id = session.get("panel_msg_id")
    if panel_id and await edit_styled_text(chat_id, panel_id, text, kb):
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
        await message.reply(f"<b>✕ ᴄᴏᴜʟᴅ ɴᴏᴛ ꜰᴇᴛᴄʜ ᴘᴏsᴛ:</b> <code>{html.escape(str(e))}</code>")
        return False

    if (
        getattr(target_msg, "forward_origin", None)
        or getattr(target_msg, "forward_date", None)
        or getattr(target_msg, "forward_from_chat", None)
        or getattr(target_msg, "forward_sender_name", None)
    ):
        await message.reply(
            "<b>✕ ᴛᴇʟᴇɢʀᴀᴍ ᴅᴏᴇs ɴᴏᴛ ᴀʟʟᴏᴡ ᴇᴅɪᴛɪɴɢ ꜰᴏʀᴡᴀʀᴅᴇᴅ ᴘᴏsᴛs.</b>\n"
            "› ᴘᴏsᴛ ɪᴛ ᴅɪʀᴇᴄᴛʟʏ (ᴡɪᴛʜᴏᴜᴛ ꜰᴏʀᴡᴀʀᴅ ᴛᴀɢ) ᴏʀ sᴇɴᴅ ᴛʜᴇ ᴏʀɪɢɪɴᴀʟ <code>t.me</code> ʟɪɴᴋ."
        )
        return False

    if getattr(target_msg, "service", None) or getattr(target_msg, "poll", None) or getattr(target_msg, "sticker", None):
        await message.reply("<b>✕ ᴛʜɪs ᴍᴇssᴀɢᴇ ᴛʏᴘᴇ ᴄᴀɴɴᴏᴛ ʙᴇ ᴇᴅɪᴛᴇᴅ.</b>")
        return False

    media_type, media_file_id = _extract_media_info(target_msg)

    session.update({
        "mode": "live",
        "state": "ready",
        "chat_id": chat_id,
        "msg_id": msg_id,
        "chat_title": chat_title,
        "is_media": bool(target_msg.media),
        "media_type": media_type,
        "media_file_id": media_file_id,
        "text": target_msg.text.html if target_msg.text else "",
        "caption": target_msg.caption.html if target_msg.caption else "",
        "keyboard": _extract_existing_keyboard(target_msg),
        "pending": None,
        "pending_publish": None,
        "repost_draft": None,
    })
    await _refresh_panel(message.chat.id, session, status="ᴘᴏsᴛ ʟᴏᴄᴋᴇᴅ &amp; ʀᴇᴀᴅʏ.")
    return True


@Client.on_message(filters.command("newpost") & filters.private)
@force_sub
async def newpost_command(client: Client, message: Message):
    user_id = message.from_user.id
    _SESSIONS[user_id] = _new_session(state="np_await_caption", mode="draft")

    prompt_text = (
        "<b>◈ ɴᴇᴡ ᴘᴏsᴛ — sᴛᴇᴘ 1/2: ᴄʟᴏɴᴇ ᴄᴀᴘᴛɪᴏɴ</b>\n\n"
        "<blockquote>"
        "› ꜰᴏʀᴡᴀʀᴅ ᴛʜᴇ <b>sᴏᴜʀᴄᴇ ᴘᴏsᴛ</b> (ᴇ.ɢ. ꜰʀᴏᴍ sᴛᴏʀᴀɢᴇ ᴄʜᴀɴɴᴇʟ) ᴡʜᴏsᴇ ᴄᴀᴘᴛɪᴏɴ ʏᴏᴜ ᴡᴀɴᴛ ᴛᴏ ᴄʟᴏɴᴇ.\n"
        "› ᴀʟʟ ʜᴛᴍʟ ᴇɴᴛɪᴛɪᴇs (ʙʟᴏᴄᴋǫᴜᴏᴛᴇs, sᴍᴀʟʟ-ᴄᴀᴘs, ʜɪᴅᴅᴇɴ ʟɪɴᴋs) ᴡɪʟʟ ʙᴇ ᴘʀᴇsᴇʀᴠᴇᴅ."
        "</blockquote>"
    )
    kb = [[api_btn("✕ ᴄᴀɴᴄᴇʟ", callback_data="pe:close", style="danger")]]
    sent = await send_styled_message(message.chat.id, prompt_text, kb)
    if sent and isinstance(sent, dict) and sent.get("result"):
        _SESSIONS[user_id]["panel_msg_id"] = sent["result"]["message_id"]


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
    parts = query.data.split(":")
    action = parts[1]
    session = _get_session(user_id)

    # Close flow
    if action == "close":
        has_active_work = bool(session and (session.get("chat_id") or (session.get("mode") == "draft" and session.get("state") == "ready")))
        if has_active_work:
            session["panel_msg_id"] = query.message.id
            await query.answer()
            target_desc = (
                "ᴛʜɪs <b>ᴜɴᴘᴜʙʟɪsʜᴇᴅ ᴅʀᴀꜰᴛ</b>"
                if session.get("mode") == "draft"
                else f"<b>{html.escape(session['chat_title'])}</b> (ᴘᴏsᴛ <code>{session['msg_id']}</code>)"
            )
            await edit_styled_text(
                query.message.chat.id,
                query.message.id,
                (
                    "<b>✕ ᴄᴏɴꜰɪʀᴍ ᴄʟᴏsᴇ</b>\n\n"
                    "<blockquote>"
                    f"› ᴄʟᴏsᴇ ᴛʜᴇ ᴇᴅɪᴛᴏʀ ᴘᴀɴᴇʟ ꜰᴏʀ {target_desc}?\n"
                    "› ᴜɴᴀᴘᴘʟɪᴇᴅ ᴄʜᴀɴɢᴇs ᴡɪʟʟ ʙᴇ ᴅɪsᴄᴀʀᴅᴇᴅ."
                    "</blockquote>"
                ),
                [
                    [
                        api_btn("✓ ʏᴇs, ᴄʟᴏsᴇ", callback_data="pe:confirm_close", style="danger"),
                        api_btn("‹ ʙᴀᴄᴋ", callback_data="pe:back", style="primary"),
                    ]
                ],
            )
            return

        _SESSIONS.pop(user_id, None)
        await query.answer("Closed")
        try:
            await query.message.delete()
        except Exception:
            pass
        return

    if action == "confirm_close":
        _SESSIONS.pop(user_id, None)
        await query.answer("Closed")
        try:
            await query.message.delete()
        except Exception:
            pass
        return

    # Change Post flow
    if action == "reselect":
        if session and session.get("chat_id"):
            session["panel_msg_id"] = query.message.id
            await query.answer()
            await edit_styled_text(
                query.message.chat.id,
                query.message.id,
                (
                    "<b>↻ ᴄᴏɴꜰɪʀᴍ ᴄʜᴀɴɢᴇ ᴘᴏsᴛ</b>\n\n"
                    "<blockquote>"
                    f"› sᴡɪᴛᴄʜ ᴀᴡᴀʏ ꜰʀᴏᴍ <b>{html.escape(session['chat_title'])}</b> "
                    f"(ᴘᴏsᴛ <code>{session['msg_id']}</code>)?"
                    "</blockquote>"
                ),
                [
                    [
                        api_btn("✓ ʏᴇs, ᴄʜᴀɴɢᴇ", callback_data="pe:confirm_reselect", style="primary"),
                        api_btn("‹ ᴋᴇᴇᴘ ᴘᴏsᴛ", callback_data="pe:back", style="danger"),
                    ]
                ],
            )
            return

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

    if action == "confirm_reselect":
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

    is_draft = bool(session and session.get("mode") == "draft")
    if not session or (not is_draft and not session.get("chat_id")):
        await query.answer("Session expired. Forward a post, send /edit or /newpost.", show_alert=True)
        return

    session["panel_msg_id"] = query.message.id

    if action == "text":
        session["state"] = "await_text"
        session["pending"] = None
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
        session["pending"] = None
        await query.answer()
        await edit_styled_text(
            query.message.chat.id,
            query.message.id,
            f"{_BUTTON_GUIDE_HTML}\n\n<b>› sᴇɴᴅ ʏᴏᴜʀ ʙᴜᴛᴛᴏɴ ʟɪɴᴇs ɴᴏᴡ:</b>",
            [[api_btn("↻ ʙᴀᴄᴋ", callback_data="pe:back", style="primary")]],
        )

    elif action == "banner":
        if not session["is_media"]:
            await query.answer("Banner change works only on media posts.", show_alert=True)
            return
        session["state"] = "await_banner"
        session["pending"] = None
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
        await query.answer()
        target_line = (
            "› <b>ᴍᴏᴅᴇ :</b> ɴᴇᴡ ᴅʀᴀꜰᴛ\n\n"
            if is_draft
            else f"› <b>ᴄʜᴀɴɴᴇʟ :</b> {html.escape(session['chat_title'])}\n› <b>ᴘᴏsᴛ ɪᴅ :</b> <code>{session['msg_id']}</code>\n\n"
        )
        await edit_styled_text(
            query.message.chat.id,
            query.message.id,
            (
                "<b>✕ ᴄᴏɴꜰɪʀᴍ ᴄʟᴇᴀʀ ʙᴜᴛᴛᴏɴs</b>\n\n"
                "<blockquote>"
                f"{target_line}"
                "✦ ᴛʜɪs ᴡɪʟʟ ʀᴇᴍᴏᴠᴇ <b>ᴀʟʟ ɪɴʟɪɴᴇ ʙᴜᴛᴛᴏɴs</b> ꜰʀᴏᴍ ᴛʜᴇ ᴘᴏsᴛ."
                "</blockquote>"
            ),
            [
                [
                    api_btn("✓ ʏᴇs, ᴄʟᴇᴀʀ", callback_data="pe:confirm_clear_btns", style="danger"),
                    api_btn("‹ ᴄᴀɴᴄᴇʟ", callback_data="pe:back", style="primary"),
                ]
            ],
        )

    elif action == "confirm_clear_btns":
        if is_draft:
            session["keyboard"] = None
            session["state"] = "ready"
            session["pending"] = None
            await query.answer("Draft buttons cleared")
            return await _refresh_panel(query.message.chat.id, session, status="ᴅʀᴀꜰᴛ ʙᴜᴛᴛᴏɴs ʀᴇᴍᴏᴠᴇᴅ.")

        ok, err = await edit_channel_reply_markup(session["chat_id"], session["msg_id"], [])
        if not ok and "message_id_invalid" in err.lower():
            try:
                await client.edit_message_reply_markup(session["chat_id"], session["msg_id"], reply_markup=None)
                ok, err = True, ""
            except Exception as pyro_err:
                client.LOGGER(__name__, client.name).warning(
                    f"Clear buttons failed chat={session['chat_id']} msg={session['msg_id']} api={err} pyro={pyro_err}"
                )
                err = str(pyro_err)

        session["state"] = "ready"
        session["pending"] = None
        if ok:
            session["keyboard"] = None
            await query.answer("Buttons cleared")
            await _refresh_panel(query.message.chat.id, session, status="ᴀʟʟ ʙᴜᴛᴛᴏɴs ʀᴇᴍᴏᴠᴇᴅ.")
        elif "message is not modified" in err.lower():
            await query.answer("No buttons to clear")
            await _refresh_panel(query.message.chat.id, session, status="ᴘᴏsᴛ ᴀʟʀᴇᴀᴅʏ ʜᴀs ɴᴏ ʙᴜᴛᴛᴏɴs.")
        elif "message_id_invalid" in err.lower():
            session["repost_draft"] = {
                "media_type": session["media_type"],
                "media_file_id": session["media_file_id"],
                "content": session["caption"] if session["is_media"] else session["text"],
                "keyboard": None,
            }
            await query.answer("In-place edit blocked", show_alert=True)
            await _offer_repost_prompt(query.message.chat.id, query.message.id, session, err)
        else:
            await query.answer("Failed", show_alert=True)
            await _refresh_panel(query.message.chat.id, session, status=_format_edit_error(err))

    elif action == "apply":
        pending = session.get("pending")
        if not pending:
            await query.answer("Nothing pending to apply.", show_alert=True)
            session["state"] = "ready"
            await _refresh_panel(query.message.chat.id, session)
            return

        p_type = pending["action"]

        # Draft mode: apply confirmed changes directly to in-memory draft
        if is_draft:
            if p_type == "text":
                if session["is_media"]:
                    session["caption"] = pending["text"]
                else:
                    session["text"] = pending["text"]
                status_msg = "ᴅʀᴀꜰᴛ ᴄᴀᴘᴛɪᴏɴ ᴜᴘᴅᴀᴛᴇᴅ."
            elif p_type == "btns":
                session["keyboard"] = pending["keyboard"]
                status_msg = "ᴅʀᴀꜰᴛ ʙᴜᴛᴛᴏɴs ᴜᴘᴅᴀᴛᴇᴅ."
            elif p_type == "banner":
                session["media_type"] = pending.get("media_type", "photo")
                session["media_file_id"] = pending["photo"]
                session["is_media"] = True
                status_msg = "ᴅʀᴀꜰᴛ ʙᴀɴɴᴇʀ ᴜᴘᴅᴀᴛᴇᴅ."
            else:
                status_msg = "ᴅʀᴀꜰᴛ ᴜᴘᴅᴀᴛᴇᴅ."

            session["state"] = "ready"
            session["pending"] = None
            await query.answer("Draft updated")
            return await _refresh_panel(query.message.chat.id, session, status=status_msg)

        # Live mode: apply confirmed changes to live channel post
        ok, err = False, ""
        status_msg = ""
        repost_draft = None

        if p_type == "text":
            new_text = pending["text"]
            repost_draft = {
                "media_type": session["media_type"],
                "media_file_id": session["media_file_id"],
                "content": new_text,
                "keyboard": session["keyboard"],
            }
            if session["is_media"]:
                ok, err = await edit_channel_caption(
                    session["chat_id"], session["msg_id"], new_text, keyboard=session["keyboard"]
                )
                if not ok and "message_id_invalid" in err.lower():
                    try:
                        await client.edit_message_caption(
                            session["chat_id"],
                            session["msg_id"],
                            caption=new_text,
                            reply_markup=_to_pyrogram_markup(session["keyboard"]),
                        )
                        ok, err = True, ""
                    except Exception as pyro_err:
                        client.LOGGER(__name__, client.name).warning(
                            f"Edit caption failed chat={session['chat_id']} msg={session['msg_id']} api={err} pyro={pyro_err}"
                        )
                        err = str(pyro_err)
                if ok:
                    session["caption"] = new_text
            else:
                ok, err = await edit_channel_text(
                    session["chat_id"], session["msg_id"], new_text, keyboard=session["keyboard"]
                )
                if not ok and "message_id_invalid" in err.lower():
                    try:
                        await client.edit_message_text(
                            session["chat_id"],
                            session["msg_id"],
                            text=new_text,
                            reply_markup=_to_pyrogram_markup(session["keyboard"]),
                            disable_web_page_preview=True,
                        )
                        ok, err = True, ""
                    except Exception as pyro_err:
                        client.LOGGER(__name__, client.name).warning(
                            f"Edit text failed chat={session['chat_id']} msg={session['msg_id']} api={err} pyro={pyro_err}"
                        )
                        err = str(pyro_err)
                if ok:
                    session["text"] = new_text
            status_msg = "ᴛᴇxᴛ / ᴄᴀᴘᴛɪᴏɴ ᴜᴘᴅᴀᴛᴇᴅ."

        elif p_type == "btns":
            keyboard = pending["keyboard"]
            repost_draft = {
                "media_type": session["media_type"],
                "media_file_id": session["media_file_id"],
                "content": session["caption"] if session["is_media"] else session["text"],
                "keyboard": keyboard,
            }
            ok, err = await edit_channel_reply_markup(session["chat_id"], session["msg_id"], keyboard)
            if not ok and "message_id_invalid" in err.lower():
                try:
                    await client.edit_message_reply_markup(
                        session["chat_id"],
                        session["msg_id"],
                        reply_markup=_to_pyrogram_markup(keyboard),
                    )
                    ok, err = True, ""
                except Exception as pyro_err:
                    client.LOGGER(__name__, client.name).warning(
                        f"Edit buttons failed chat={session['chat_id']} msg={session['msg_id']} api={err} pyro={pyro_err}"
                    )
                    err = str(pyro_err)
            if ok:
                session["keyboard"] = keyboard
            status_msg = "ʙᴜᴛᴛᴏɴs ᴜᴘᴅᴀᴛᴇᴅ."

        elif p_type == "banner":
            photo_ref = pending["photo"]
            repost_draft = {
                "media_type": "photo",
                "media_file_id": photo_ref,
                "content": session["caption"],
                "keyboard": session["keyboard"],
            }
            ok, err = await edit_channel_media(
                session["chat_id"],
                session["msg_id"],
                photo=photo_ref,
                caption=session["caption"],
                keyboard=session["keyboard"],
            )
            if ok:
                session["media_type"] = "photo"
                session["media_file_id"] = photo_ref
            else:
                client.LOGGER(__name__, client.name).warning(
                    f"Edit banner failed chat={session['chat_id']} msg={session['msg_id']} api={err}"
                )
            status_msg = "ʙᴀɴɴᴇʀ ᴜᴘᴅᴀᴛᴇᴅ."

        session["state"] = "ready"
        session["pending"] = None

        if ok:
            session["repost_draft"] = None
            await query.answer("Applied")
            await _refresh_panel(query.message.chat.id, session, status=status_msg)
        elif "message is not modified" in err.lower():
            session["repost_draft"] = None
            await query.answer("No changes detected")
            await _refresh_panel(query.message.chat.id, session, status="ɴᴏ ᴄʜᴀɴɢᴇs ᴅᴇᴛᴇᴄᴛᴇᴅ.")
        elif "message_id_invalid" in err.lower() and repost_draft:
            session["repost_draft"] = repost_draft
            await query.answer("In-place edit blocked", show_alert=True)
            await _offer_repost_prompt(query.message.chat.id, query.message.id, session, err)
        else:
            await query.answer("Failed", show_alert=True)
            await _refresh_panel(query.message.chat.id, session, status=_format_edit_error(err))

    elif action == "preview_draft":
        if not is_draft:
            return await query.answer("Preview is for drafts.", show_alert=True)
        await query.answer("Sending preview...")
        content = session["caption"] if session["is_media"] else session["text"]
        ok, _, err = await _send_to_single_channel(
            client=client,
            chat_id=query.message.chat.id,
            media_type=session["media_type"],
            media_file_id=session["media_file_id"],
            caption=content,
            keyboard=session["keyboard"],
            silent=True,
        )
        if not ok:
            await query.message.reply(f"<b>✕ ᴘʀᴇᴠɪᴇᴡ ꜰᴀɪʟᴇᴅ:</b> <code>{html.escape(err)}</code>")

    elif action == "pub_pick":
        if not is_draft:
            return await query.answer("Already a live post.", show_alert=True)
        await query.answer()
        await _render_draft_channel_picker(client, query.message.chat.id, session, purpose="publish")

    elif action == "pub_addch":
        purpose = parts[2] if len(parts) > 2 else "publish"
        session["state"] = "await_pub_channel"
        session["pending_publish"] = {"purpose": purpose}
        await query.answer()
        await edit_styled_text(
            query.message.chat.id,
            query.message.id,
            (
                "<b>+ ᴀᴅᴅ ᴛᴀʀɢᴇᴛ ᴄʜᴀɴɴᴇʟ</b>\n\n"
                "<blockquote>› sᴇɴᴅ <b>ᴄʜᴀɴɴᴇʟ ɪᴅ</b> (<code>-100...</code>), "
                "<b>@ᴜsᴇʀɴᴀᴍᴇ</b>, ᴏʀ <b>ꜰᴏʀᴡᴀʀᴅ</b> ᴀ ᴘᴏsᴛ ꜰʀᴏᴍ ɪᴛ.</blockquote>"
            ),
            [[api_btn("‹ ʙᴀᴄᴋ", callback_data="pe:back", style="primary")]],
        )

    elif action == "pub_sel":
        purpose = parts[2]
        target_cid = int(parts[3])
        ok, cid, title, perm_err = await _verify_permissions(client, target_cid, user_id, require_post=True)
        if not ok:
            await query.answer("Permission error", show_alert=True)
            return await _render_draft_channel_picker(client, query.message.chat.id, session, purpose=purpose, status=perm_err)

        await client.mongodb.add_saved_schedule_channel(cid, title)

        if purpose == "schedule":
            await query.answer()
            from plugins.scheduler import start_schedule_from_editor
            content = session["caption"] if session["is_media"] else session["text"]
            return await start_schedule_from_editor(
                client=client,
                user_id=user_id,
                chat_id=query.message.chat.id,
                panel_msg_id=query.message.id,
                target_chat_id=cid,
                target_title=title,
                media_type=session["media_type"],
                media_file_id=session["media_file_id"],
                caption=content,
                reply_markup=session.get("keyboard"),
            )

        # Mandatory Confirmation Guard before publishing live
        session["pending_publish"] = {"chat_id": cid, "title": title, "purpose": "publish"}
        session["state"] = "confirm_publish"
        await query.answer()
        await _render_publish_confirm(query.message.chat.id, session)

    elif action == "do_publish":
        pub = session.get("pending_publish")
        if not pub or not pub.get("chat_id"):
            await query.answer("No target channel selected.", show_alert=True)
            session["state"] = "ready"
            return await _refresh_panel(query.message.chat.id, session)

        target_cid = pub["chat_id"]
        target_title = pub["title"]
        content = session["caption"] if session["is_media"] else session["text"]

        ok, new_msg_id, err = await _send_to_single_channel(
            client=client,
            chat_id=target_cid,
            media_type=session["media_type"],
            media_file_id=session["media_file_id"],
            caption=content,
            keyboard=session["keyboard"],
            silent=False,
        )
        if not ok or not new_msg_id:
            session["state"] = "ready"
            session["pending_publish"] = None
            await query.answer("Publish failed", show_alert=True)
            return await _refresh_panel(
                query.message.chat.id,
                session,
                status=f"ᴘᴜʙʟɪsʜ ꜰᴀɪʟᴇᴅ: <code>{html.escape(err)}</code>",
            )

        # Promote draft to live post owned by PostEditorBot
        session.update({
            "mode": "live",
            "state": "ready",
            "chat_id": target_cid,
            "msg_id": new_msg_id,
            "chat_title": target_title,
            "pending_publish": None,
        })
        await query.answer("Published!")
        await _refresh_panel(
            query.message.chat.id,
            session,
            status=f"ᴘᴜʙʟɪsʜᴇᴅ ᴛᴏ <b>{html.escape(target_title)}</b> (ᴘᴏsᴛ <code>{new_msg_id}</code>).",
        )

    elif action == "repost_replace":
        draft = session.get("repost_draft")
        if not draft:
            await query.answer("Nothing to repost.", show_alert=True)
            return await _refresh_panel(query.message.chat.id, session)

        chat_id = session["chat_id"]
        old_msg_id = session["msg_id"]

        ok, new_msg_id, err = await _send_to_single_channel(
            client=client,
            chat_id=chat_id,
            media_type=draft["media_type"],
            media_file_id=draft["media_file_id"],
            caption=draft["content"],
            keyboard=draft["keyboard"],
            silent=False,
        )
        if not ok or not new_msg_id:
            await query.answer("Repost failed", show_alert=True)
            return await _refresh_panel(
                query.message.chat.id,
                session,
                status=f"ʀᴇᴘᴏsᴛ ꜰᴀɪʟᴇᴅ (ᴄʜᴇᴄᴋ <b>ᴘᴏsᴛ ᴍᴇssᴀɢᴇs</b> ʀɪɢʜᴛs): <code>{html.escape(err)}</code>",
            )

        deleted_note = ""
        del_ok, _, del_err = await _post_detailed(
            "deleteMessage", {"chat_id": chat_id, "message_id": old_msg_id}
        )
        if not del_ok:
            try:
                deleted_count = await client.delete_messages(chat_id, old_msg_id)
                if not deleted_count:
                    deleted_note = f" (ᴏʟᴅ ᴘᴏsᴛ ɴᴏᴛ ᴅᴇʟᴇᴛᴇᴅ: <code>{html.escape(del_err or 'returned 0')}</code>)"
            except Exception as del_pyro_err:
                client.LOGGER(__name__, client.name).warning(
                    f"Delete old post failed chat={chat_id} msg={old_msg_id} api={del_err} pyro={del_pyro_err}"
                )
                deleted_note = f" (ᴏʟᴅ ᴘᴏsᴛ ɴᴏᴛ ᴅᴇʟᴇᴛᴇᴅ: <code>{html.escape(str(del_pyro_err))}</code>)"

        session["msg_id"] = new_msg_id
        session["media_type"] = draft["media_type"]
        session["media_file_id"] = draft["media_file_id"]
        session["is_media"] = bool(draft["media_type"])
        if session["is_media"]:
            session["caption"] = draft["content"]
        else:
            session["text"] = draft["content"]
        session["keyboard"] = draft["keyboard"]
        session["repost_draft"] = None
        session["state"] = "ready"

        await query.answer("Reposted & replaced!")
        await _refresh_panel(
            query.message.chat.id,
            session,
            status=f"ʀᴇᴘᴏsᴛᴇᴅ &amp; ʀᴇᴘʟᴀᴄᴇᴅ (ɴᴇᴡ ɪᴅ: <code>{new_msg_id}</code>){deleted_note}.",
        )

    elif action == "schedule":
        if user_id != OWNER_ID and user_id not in getattr(client, "admins", []):
            return await query.answer("Only bot admins can schedule posts.", show_alert=True)
        await query.answer()

        if is_draft:
            return await _render_draft_channel_picker(client, query.message.chat.id, session, purpose="schedule")

        try:
            target_msg = await client.get_messages(session["chat_id"], session["msg_id"])
        except Exception:
            target_msg = None

        media_type, media_file_id = _extract_media_info(target_msg) if target_msg else (session["media_type"], session["media_file_id"])
        cap = session["caption"] if session["is_media"] else session["text"]
        if target_msg:
            cap = (
                target_msg.caption.html if target_msg.caption
                else (target_msg.text.html if target_msg.text else cap)
            )

        from plugins.scheduler import start_schedule_from_editor
        await start_schedule_from_editor(
            client=client,
            user_id=user_id,
            chat_id=query.message.chat.id,
            panel_msg_id=query.message.id,
            target_chat_id=session["chat_id"],
            target_title=session["chat_title"],
            media_type=media_type,
            media_file_id=media_file_id,
            caption=cap,
            reply_markup=session.get("keyboard"),
        )

    elif action == "back":
        session["state"] = "ready"
        session["pending"] = None
        session["pending_publish"] = None
        session["repost_draft"] = None
        await query.answer()
        await _refresh_panel(query.message.chat.id, session)


@Client.on_message(filters.private & ~filters.regex(r"^/"), group=2)
async def post_editor_input_handler(client: Client, message: Message):
    user_id = message.from_user.id
    session = _get_session(user_id)

    fwd_chat_id, fwd_msg_id = _get_forward_channel_info(message)
    is_forwarded_channel_post = bool(fwd_chat_id and fwd_msg_id)

    # Auto-lock directly forwarded channel posts when idle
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
        if is_forwarded_channel_post and session.get("mode") != "draft":
            session["panel_msg_id"] = None
            await _lock_target_post(client, message, session)
            message.stop_propagation()
        return

    if state in ("confirm_apply", "confirm_publish"):
        return

    # /newpost Step 1: Clone Caption from Forwarded Post
    if state == "np_await_caption":
        html_caption = message.caption.html if message.caption else (message.text.html if message.text else "")
        plain_text = (message.caption or message.text or "").strip()

        if not html_caption.strip() or not plain_text:
            await message.reply("<b>✕ ɴᴏ ᴄᴀᴘᴛɪᴏɴ ᴏʀ ᴛᴇxᴛ ꜰᴏᴜɴᴅ. ꜰᴏʀᴡᴀʀᴅ ᴀ ᴘᴏsᴛ ᴡɪᴛʜ ᴀ ᴄᴀᴘᴛɪᴏɴ.</b>")
            message.stop_propagation()
            return

        if len(plain_text) > _MAX_CAPTION_LEN:
            await message.reply(
                f"<b>✕ ᴄᴀᴘᴛɪᴏɴ ᴛᴏᴏ ʟᴏɴɢ ({len(plain_text)}/{_MAX_CAPTION_LEN} ᴄʜᴀʀs).</b>\n"
                "› ᴛᴇʟᴇɢʀᴀᴍ ᴘʜᴏᴛᴏ ᴄᴀᴘᴛɪᴏɴs ᴍᴜsᴛ ʙᴇ 1024 ᴄʜᴀʀᴀᴄᴛᴇʀs ᴏʀ ʟᴇss."
            )
            message.stop_propagation()
            return

        session["caption"] = html_caption
        session["state"] = "np_await_banner"

        step2_text = (
            "<b>◎ ɴᴇᴡ ᴘᴏsᴛ — sᴛᴇᴘ 2/2: ᴀᴛᴛᴀᴄʜ ᴄᴜsᴛᴏᴍ ʙᴀɴɴᴇʀ</b>\n\n"
            "<blockquote>"
            f"› <b>ᴄʟᴏɴᴇᴅ ᴄᴀᴘᴛɪᴏɴ :</b> <code>{_safe_preview(html_caption, 140)}</code>\n"
            f"› <b>ʟᴇɴɢᴛʜ :</b> <code>{len(plain_text)}/{_MAX_CAPTION_LEN}</code>\n\n"
            "✦ ɴᴏᴡ sᴇɴᴅ ʏᴏᴜʀ <b>ᴄᴜsᴛᴏᴍ ʙᴀɴɴᴇʀ ᴘʜᴏᴛᴏ</b> (ᴏʀ ɪᴍᴀɢᴇ ꜰɪʟᴇ)."
            "</blockquote>"
        )
        kb = [[api_btn("✕ ᴄᴀɴᴄᴇʟ", callback_data="pe:close", style="danger")]]
        panel_id = session.get("panel_msg_id")
        if panel_id and await edit_styled_text(message.chat.id, panel_id, step2_text, kb):
            pass
        else:
            sent = await send_styled_message(message.chat.id, step2_text, kb)
            if sent and isinstance(sent, dict) and sent.get("result"):
                session["panel_msg_id"] = sent["result"]["message_id"]
        message.stop_propagation()
        return

    # /newpost Step 2: Attach Custom Banner Image
    if state == "np_await_banner":
        media_type, file_id = None, None
        if message.photo:
            media_type, file_id = "photo", message.photo.file_id
        elif message.document and (message.document.mime_type or "").startswith("image/"):
            media_type, file_id = "document", message.document.file_id

        if not file_id:
            await message.reply("<b>✕ ᴘʟᴇᴀsᴇ sᴇɴᴅ ᴀ ᴘʜᴏᴛᴏ ᴏʀ ɪᴍᴀɢᴇ ᴅᴏᴄᴜᴍᴇɴᴛ ꜰᴏʀ ᴛʜᴇ ʙᴀɴɴᴇʀ.</b>")
            message.stop_propagation()
            return

        session.update({
            "mode": "draft",
            "state": "ready",
            "is_media": True,
            "media_type": media_type,
            "media_file_id": file_id,
            "keyboard": None,
            "pending": None,
            "pending_publish": None,
        })
        await _refresh_panel(message.chat.id, session, status="ᴅʀᴀꜰᴛ ᴄʀᴇᴀᴛᴇᴅ &amp; ʀᴇᴀᴅʏ.")
        message.stop_propagation()
        return

    # Add Target Channel for Draft Publish / Schedule
    if state == "await_pub_channel":
        purpose = (session.get("pending_publish") or {}).get("purpose", "publish")
        raw_chat = None
        if fwd_chat_id:
            raw_chat = fwd_chat_id
        elif message.text:
            t = message.text.strip()
            raw_chat = int(t) if t.lstrip("-").isdigit() else t

        if not raw_chat:
            await message.reply("<b>✕ sᴇɴᴅ ᴀ ᴠᴀʟɪᴅ ᴄʜᴀɴɴᴇʟ ɪᴅ, @ᴜsᴇʀɴᴀᴍᴇ, ᴏʀ ꜰᴏʀᴡᴀʀᴅ ᴀ ᴄʜᴀɴɴᴇʟ ᴘᴏsᴛ.</b>")
            message.stop_propagation()
            return

        ok, cid, title, err = await _verify_permissions(client, raw_chat, user_id, require_post=True)
        if not ok:
            await message.reply(f"<b>✕ {err}</b>")
            message.stop_propagation()
            return

        await client.mongodb.add_saved_schedule_channel(cid, title)

        if purpose == "schedule":
            session["state"] = "ready"
            session["pending_publish"] = None
            from plugins.scheduler import start_schedule_from_editor
            content = session["caption"] if session["is_media"] else session["text"]
            await start_schedule_from_editor(
                client=client,
                user_id=user_id,
                chat_id=message.chat.id,
                panel_msg_id=session.get("panel_msg_id") or message.id,
                target_chat_id=cid,
                target_title=title,
                media_type=session["media_type"],
                media_file_id=session["media_file_id"],
                caption=content,
                reply_markup=session.get("keyboard"),
            )
            message.stop_propagation()
            return

        session["pending_publish"] = {"chat_id": cid, "title": title, "purpose": "publish"}
        session["state"] = "confirm_publish"
        await _render_publish_confirm(message.chat.id, session)
        message.stop_propagation()
        return

    # 1. Resolve target channel post
    if state == "await_target":
        await _lock_target_post(client, message, session)
        message.stop_propagation()
        return

    # 2. Stage Text / Caption -> Ask Confirmation
    if state == "await_text":
        new_text = message.text.html if message.text else (message.caption.html if message.caption else "")
        plain_text = (message.text or message.caption or "").strip()
        if not new_text:
            await message.reply("<b>✕ sᴇɴᴅ ᴠᴀʟɪᴅ ᴛᴇxᴛ ᴏʀ ᴄᴀᴘᴛɪᴏɴ.</b>")
            return
        if session["is_media"] and len(plain_text) > _MAX_CAPTION_LEN:
            await message.reply(f"<b>✕ ᴄᴀᴘᴛɪᴏɴ ᴛᴏᴏ ʟᴏɴɢ ({len(plain_text)}/{_MAX_CAPTION_LEN} ᴄʜᴀʀs).</b>")
            return

        session["pending"] = {"action": "text", "text": new_text}
        session["state"] = "confirm_apply"

        target_info = (
            "› <b>ᴍᴏᴅᴇ :</b> ɴᴇᴡ ᴅʀᴀꜰᴛ\n"
            if session.get("mode") == "draft"
            else f"› <b>ᴄʜᴀɴɴᴇʟ :</b> {html.escape(session['chat_title'])}\n› <b>ᴘᴏsᴛ ɪᴅ :</b> <code>{session['msg_id']}</code>\n"
        )
        confirm_text = (
            "<b>◈ ᴄᴏɴꜰɪʀᴍ ᴛᴇxᴛ / ᴄᴀᴘᴛɪᴏɴ ᴜᴘᴅᴀᴛᴇ</b>\n\n"
            "<blockquote>"
            f"{target_info}"
            f"› <b>ᴘʀᴇᴠɪᴇᴡ :</b> <code>{_safe_preview(new_text)}</code>"
            "</blockquote>"
        )
        kb = [
            [
                api_btn("✓ ᴀᴘᴘʟʏ ᴄʜᴀɴɢᴇs", callback_data="pe:apply", style="success"),
                api_btn("✎ ᴇᴅɪᴛ ᴀɢᴀɪɴ", callback_data="pe:text", style="primary"),
            ],
            [api_btn("✕ ᴄᴀɴᴄᴇʟ", callback_data="pe:back", style="danger")],
        ]
        panel_id = session.get("panel_msg_id")
        if panel_id and await edit_styled_text(message.chat.id, panel_id, confirm_text, kb):
            pass
        else:
            sent = await send_styled_message(message.chat.id, confirm_text, kb)
            if sent and isinstance(sent, dict) and sent.get("result"):
                session["panel_msg_id"] = sent["result"]["message_id"]
        message.stop_propagation()
        return

    # 3. Stage Inline Buttons -> Ask Confirmation
    if state == "await_btns":
        raw = (message.text or "").strip()
        keyboard, parse_err = _parse_buttons_input(raw)
        if parse_err:
            await message.reply(f"<b>✕ {parse_err}</b>")
            return

        total_rows = len(keyboard)
        total_btns = sum(len(r) for r in keyboard)
        session["pending"] = {"action": "btns", "keyboard": keyboard}
        session["state"] = "confirm_apply"

        target_info = (
            "› <b>ᴍᴏᴅᴇ :</b> ɴᴇᴡ ᴅʀᴀꜰᴛ\n"
            if session.get("mode") == "draft"
            else f"› <b>ᴄʜᴀɴɴᴇʟ :</b> {html.escape(session['chat_title'])}\n› <b>ᴘᴏsᴛ ɪᴅ :</b> <code>{session['msg_id']}</code>\n"
        )
        confirm_text = (
            "<b>❖ ᴄᴏɴꜰɪʀᴍ ʙᴜᴛᴛᴏɴs ᴜᴘᴅᴀᴛᴇ</b>\n\n"
            "<blockquote>"
            f"{target_info}"
            f"› <b>ʟᴀʏᴏᴜᴛ :</b> {total_btns} ʙᴜᴛᴛᴏɴ(s) ɪɴ {total_rows} ʀᴏᴡ(s)"
            "</blockquote>"
        )
        kb = [
            [
                api_btn("✓ ᴀᴘᴘʟʏ ʙᴜᴛᴛᴏɴs", callback_data="pe:apply", style="success"),
                api_btn("✎ ᴇᴅɪᴛ ᴀɢᴀɪɴ", callback_data="pe:btns", style="primary"),
            ],
            [api_btn("✕ ᴄᴀɴᴄᴇʟ", callback_data="pe:back", style="danger")],
        ]
        panel_id = session.get("panel_msg_id")
        if panel_id and await edit_styled_text(message.chat.id, panel_id, confirm_text, kb):
            pass
        else:
            sent = await send_styled_message(message.chat.id, confirm_text, kb)
            if sent and isinstance(sent, dict) and sent.get("result"):
                session["panel_msg_id"] = sent["result"]["message_id"]
        message.stop_propagation()
        return

    # 4. Stage Banner / Photo -> Ask Confirmation
    if state == "await_banner":
        photo_ref = None
        media_type = "photo"
        media_label = ""
        if message.photo:
            photo_ref = message.photo.file_id
            media_label = "Telegram Photo"
        elif message.document and (message.document.mime_type or "").startswith("image/"):
            photo_ref = message.document.file_id
            media_type = "document"
            media_label = "Image Document"
        elif message.text and _is_valid_url(message.text.strip()):
            photo_ref = message.text.strip()
            media_label = "Image URL"

        if not photo_ref:
            await message.reply("<b>✕ sᴇɴᴅ ᴀ ᴘʜᴏᴛᴏ, ɪᴍᴀɢᴇ ᴅᴏᴄᴜᴍᴇɴᴛ, ᴏʀ ᴠᴀʟɪᴅ ɪᴍᴀɢᴇ ᴜʀʟ.</b>")
            return

        session["pending"] = {"action": "banner", "photo": photo_ref, "media_type": media_type}
        session["state"] = "confirm_apply"

        target_info = (
            "› <b>ᴍᴏᴅᴇ :</b> ɴᴇᴡ ᴅʀᴀꜰᴛ\n"
            if session.get("mode") == "draft"
            else f"› <b>ᴄʜᴀɴɴᴇʟ :</b> {html.escape(session['chat_title'])}\n› <b>ᴘᴏsᴛ ɪᴅ :</b> <code>{session['msg_id']}</code>\n"
        )
        confirm_text = (
            "<b>◎ ᴄᴏɴꜰɪʀᴍ ʙᴀɴɴᴇʀ ᴜᴘᴅᴀᴛᴇ</b>\n\n"
            "<blockquote>"
            f"{target_info}"
            f"› <b>sᴏᴜʀᴄᴇ :</b> {media_label}"
            "</blockquote>"
        )
        kb = [
            [
                api_btn("✓ ᴀᴘᴘʟʏ ʙᴀɴɴᴇʀ", callback_data="pe:apply", style="success"),
                api_btn("✎ ᴄʜᴀɴɢᴇ ᴀɢᴀɪɴ", callback_data="pe:banner", style="primary"),
            ],
            [api_btn("✕ ᴄᴀɴᴄᴇʟ", callback_data="pe:back", style="danger")],
        ]
        panel_id = session.get("panel_msg_id")
        if panel_id and await edit_styled_text(message.chat.id, panel_id, confirm_text, kb):
            pass
        else:
            sent = await send_styled_message(message.chat.id, confirm_text, kb)
            if sent and isinstance(sent, dict) and sent.get("result"):
                session["panel_msg_id"] = sent["result"]["message_id"]
        message.stop_propagation()
        return