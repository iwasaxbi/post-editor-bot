import html
import re
import time
import uuid
from datetime import datetime, timedelta, timezone

from pyrogram import Client, filters
from pyrogram.enums import ChatMemberStatus, ChatType
from pyrogram.types import Message, CallbackQuery

from config import OWNER_ID
from helper.bot_api import api_btn, send_styled_message, edit_styled_text
from helper.scheduler_worker import IST, publish_scheduled_post

# Per-admin interactive scheduling draft state
_SCHED_DRAFTS: dict[int, dict] = {}
_DRAFT_TTL = 900  # 15 minutes
_PER_PAGE = 5


def _is_admin(client: Client, user_id: int) -> bool:
    return user_id == OWNER_ID or user_id in getattr(client, "admins", [])


def _get_draft(user_id: int) -> dict | None:
    draft = _SCHED_DRAFTS.get(user_id)
    if not draft:
        return None
    if (time.monotonic() - draft["ts"]) > _DRAFT_TTL:
        _SCHED_DRAFTS.pop(user_id, None)
        return None
    draft["ts"] = time.monotonic()
    return draft


def _fmt_ist(dt_utc: datetime) -> str:
    dt_ist = dt_utc.replace(tzinfo=timezone.utc).astimezone(IST)
    return dt_ist.strftime("%d-%m-%Y %I:%M %p IST")


def _parse_custom_ist(raw: str) -> tuple[datetime | None, str]:
    """Accepts 'DD-MM-YYYY HH:MM' or 'DD-MM HH:MM' (24-hr IST). Returns naive UTC datetime."""
    text = raw.strip()
    now_ist = datetime.now(IST)
    dt_ist = None

    for fmt in ("%d-%m-%Y %H:%M", "%d/%m/%Y %H:%M"):
        try:
            dt_ist = datetime.strptime(text, fmt).replace(tzinfo=IST)
            break
        except ValueError:
            pass

    if dt_ist is None:
        for fmt in ("%d-%m %H:%M", "%d/%m %H:%M"):
            try:
                parsed = datetime.strptime(text, fmt)
                dt_ist = parsed.replace(year=now_ist.year, tzinfo=IST)
                if dt_ist <= now_ist:
                    dt_ist = dt_ist.replace(year=now_ist.year + 1)
                break
            except ValueError:
                pass

    if dt_ist is None:
        return None, (
            "ɪɴᴠᴀʟɪᴅ ꜰᴏʀᴍᴀᴛ. ᴜsᴇ:\n"
            "<code>DD-MM-YYYY HH:MM</code> (ᴇ.ɢ. <code>15-12-2026 21:30</code>)\n"
            "ᴏʀ <code>DD-MM HH:MM</code> (ᴇ.ɢ. <code>15-12 21:30</code>)"
        )

    if dt_ist <= now_ist + timedelta(seconds=30):
        return None, "sᴄʜᴇᴅᴜʟᴇᴅ ᴛɪᴍᴇ ᴍᴜsᴛ ʙᴇ ɪɴ ᴛʜᴇ <b>ꜰᴜᴛᴜʀᴇ</b> (ɪsᴛ)."

    return dt_ist.astimezone(timezone.utc).replace(tzinfo=None), ""


async def _verify_channel_post_rights(client: Client, raw_chat: int | str) -> tuple[bool, int | None, str, str]:
    try:
        chat = await client.get_chat(raw_chat)
    except Exception:
        return False, None, "", "ᴄᴀɴɴᴏᴛ ᴀᴄᴄᴇss ᴄʜᴀɴɴᴇʟ. ᴀᴅᴅ ʙᴏᴛ ᴀs ᴀᴅᴍɪɴ ꜰɪʀsᴛ."
    if chat.type != ChatType.CHANNEL:
        return False, None, "", "ᴏɴʟʏ <b>ᴄʜᴀɴɴᴇʟs</b> ᴀʀᴇ sᴜᴘᴘᴏʀᴛᴇᴅ."
    try:
        me = await client.get_chat_member(chat.id, "me")
        if me.status != ChatMemberStatus.ADMINISTRATOR or not (me.privileges and me.privileges.can_post_messages):
            return False, None, "", "ʙᴏᴛ ɴᴇᴇᴅs <b>ᴘᴏsᴛ ᴍᴇssᴀɢᴇs</b> ᴀᴅᴍɪɴ ʀɪɢʜᴛs."
    except Exception:
        return False, None, "", "ꜰᴀɪʟᴇᴅ ᴛᴏ ᴠᴇʀɪꜰʏ ʙᴏᴛ ᴀᴅᴍɪɴ ʀɪɢʜᴛs."
    return True, chat.id, (chat.title or str(chat.id)), ""


async def _render_channel_picker(client: Client, chat_id: int, draft: dict, status: str = ""):
    saved = await client.mongodb.get_saved_schedule_channels()
    selected: dict[int, str] = draft["targets"]

    lines = []
    if selected:
        for cid, title in selected.items():
            lines.append(f"✓ <b>{html.escape(title)}</b> (<code>{cid}</code>)")
    else:
        lines.append("<i>ɴᴏ ᴄʜᴀɴɴᴇʟ sᴇʟᴇᴄᴛᴇᴅ ʏᴇᴛ</i>")

    text = (
        "<b>⏰ sᴄʜᴇᴅᴜʟᴇ ᴘᴏsᴛ — sᴛᴇᴘ 1/3: ᴛᴀʀɢᴇᴛ ᴄʜᴀɴɴᴇʟ(s)</b>\n\n"
        "<blockquote>" + "\n".join(lines) + "</blockquote>\n\n"
        "› ᴛᴀᴘ sᴀᴠᴇᴅ ᴄʜᴀɴɴᴇʟs ʙᴇʟᴏᴡ ᴛᴏ ᴛᴏɢɢʟᴇ, ᴏʀ ᴛᴀᴘ <b>+ ᴀᴅᴅ ᴄʜᴀɴɴᴇʟ</b>."
    )
    if status:
        text += f"\n\n<b>✦ sᴛᴀᴛᴜs :</b> {status}"

    kb = []
    for cid_str, title in saved.items():
        cid = int(cid_str)
        is_sel = cid in selected
        prefix = "✓ " if is_sel else "+ "
        kb.append([api_btn(f"{prefix}{title[:28]}", callback_data=f"sched:togch:{cid}", style="success" if is_sel else "primary")])

    kb.append([api_btn("+ ᴀᴅᴅ ᴄʜᴀɴɴᴇʟ (ɪᴅ / @ᴜsᴇʀ / ꜰᴏʀᴡᴀʀᴅ)", callback_data="sched:addch", style="primary")])
    nav = []
    if selected:
        nav.append(api_btn("ɴᴇxᴛ: ᴅᴀᴛᴇ & ᴛɪᴍᴇ ›", callback_data="sched:step_time", style="success"))
    nav.append(api_btn("✕ ᴄᴀɴᴄᴇʟ", callback_data="sched:cancel", style="danger"))
    kb.append(nav)

    panel_id = draft.get("panel_msg_id")
    if panel_id and await edit_styled_text(chat_id, panel_id, text, kb):
        return
    sent = await send_styled_message(chat_id, text, kb)
    if sent and isinstance(sent, dict) and sent.get("result"):
        draft["panel_msg_id"] = sent["result"]["message_id"]


async def _render_time_picker(chat_id: int, draft: dict, status: str = ""):
    now_ist = datetime.now(IST).strftime("%d-%m-%Y %I:%M %p IST")
    is_resched = bool(draft.get("reschedule_job_id"))
    header = "🕒 ʀᴇsᴄʜᴇᴅᴜʟᴇ ᴘᴏsᴛ" if is_resched else "⏰ sᴄʜᴇᴅᴜʟᴇ ᴘᴏsᴛ — sᴛᴇᴘ 2/3: ᴅᴀᴛᴇ &amp; ᴛɪᴍᴇ"
    text = (
        f"<b>{header}</b>\n\n"
        "<blockquote>"
        f"› <b>ᴄᴜʀʀᴇɴᴛ ɪsᴛ :</b> <code>{now_ist}</code>\n"
        "› ᴄʜᴏᴏsᴇ ᴀ ǫᴜɪᴄᴋ ᴘʀᴇsᴇᴛ ᴏʀ ᴇɴᴛᴇʀ ᴀ ᴄᴜsᴛᴏᴍ ᴅᴀᴛᴇ &amp; ᴛɪᴍᴇ."
        "</blockquote>"
    )
    if status:
        text += f"\n\n<b>✦ sᴛᴀᴛᴜs :</b> {status}"

    kb = [
        [
            api_btn("ᴛᴏᴅᴀʏ 9:30 ᴘᴍ", callback_data="sched:preset:today2130", style="primary"),
            api_btn("ᴛᴏᴍᴏʀʀᴏᴡ 9:30 ᴘᴍ", callback_data="sched:preset:tom2130", style="primary"),
        ],
        [
            api_btn("+1 ʜᴏᴜʀ", callback_data="sched:preset:plus1h", style="primary"),
            api_btn("+6 ʜᴏᴜʀs", callback_data="sched:preset:plus6h", style="primary"),
        ],
        [api_btn("✍ ᴄᴜsᴛᴏᴍ ᴅᴀᴛᴇ & ᴛɪᴍᴇ", callback_data="sched:custom_time", style="primary")],
        [
            api_btn("‹ ʙᴀᴄᴋ", callback_data="sched:back_queue" if is_resched else "sched:step_ch", style="primary"),
            api_btn("✕ ᴄᴀɴᴄᴇʟ", callback_data="sched:cancel", style="danger"),
        ],
    ]
    panel_id = draft.get("panel_msg_id")
    if panel_id and await edit_styled_text(chat_id, panel_id, text, kb):
        return
    sent = await send_styled_message(chat_id, text, kb)
    if sent and isinstance(sent, dict) and sent.get("result"):
        draft["panel_msg_id"] = sent["result"]["message_id"]


async def _render_preview(chat_id: int, draft: dict):
    targets_str = ", ".join(html.escape(t) for t in draft["targets"].values())
    ist_str = _fmt_ist(draft["scheduled_time_utc"])
    pin_str = "✓ ᴏɴ" if draft["auto_pin"] else "✕ ᴏꜰꜰ"
    silent_str = "✓ ᴏɴ" if draft["silent"] else "✕ ᴏꜰꜰ"
    plain_cap = re.sub(r"<[^>]+>", "", draft.get("caption", "")).strip()
    preview_cap = html.escape(plain_cap[:140] + ("..." if len(plain_cap) > 140 else "")) or "(empty)"
    btn_count = sum(len(r) for r in (draft.get("reply_markup") or []))

    text = (
        "<b>👁 ꜰɪɴᴀʟ sᴄʜᴇᴅᴜʟᴇ ᴘʀᴇᴠɪᴇᴡ — sᴛᴇᴘ 3/3</b>\n\n"
        "<blockquote>"
        f"› <b>ᴄʜᴀɴɴᴇʟs :</b> {targets_str}\n"
        f"› <b>ᴛɪᴍᴇ (ɪsᴛ) :</b> <code>{ist_str}</code>\n"
        f"› <b>ᴀᴜᴛᴏ-ᴘɪɴ :</b> {pin_str}\n"
        f"› <b>sɪʟᴇɴᴛ sᴇɴᴅ :</b> {silent_str}\n"
        f"› <b>ᴍᴇᴅɪᴀ :</b> {draft.get('media_type') or 'ᴛᴇxᴛ ᴏɴʟʏ'} | <b>ʙᴜᴛᴛᴏɴs :</b> {btn_count}\n"
        f"› <b>ᴄᴀᴘᴛɪᴏɴ :</b> <code>{preview_cap}</code>"
        "</blockquote>"
    )
    kb = [
        [
            api_btn(f"📌 ᴀᴜᴛᴏ-ᴘɪɴ: {'ᴏɴ' if draft['auto_pin'] else 'ᴏꜰꜰ'}", callback_data="sched:tog_pin", style="success" if draft["auto_pin"] else "primary"),
            api_btn(f"🔕 sɪʟᴇɴᴛ: {'ᴏɴ' if draft['silent'] else 'ᴏꜰꜰ'}", callback_data="sched:tog_silent", style="success" if draft["silent"] else "primary"),
        ],
        [
            api_btn("✓ ᴄᴏɴꜰɪʀᴍ sᴄʜᴇᴅᴜʟᴇ", callback_data="sched:confirm", style="success"),
            api_btn("‹ ᴄʜᴀɴɢᴇ ᴛɪᴍᴇ", callback_data="sched:step_time", style="primary"),
        ],
        [api_btn("✕ ᴄᴀɴᴄᴇʟ", callback_data="sched:cancel", style="danger")],
    ]
    panel_id = draft.get("panel_msg_id")
    if panel_id and await edit_styled_text(chat_id, panel_id, text, kb):
        return
    sent = await send_styled_message(chat_id, text, kb)
    if sent and isinstance(sent, dict) and sent.get("result"):
        draft["panel_msg_id"] = sent["result"]["message_id"]


async def start_schedule_from_editor(
    client: Client,
    user_id: int,
    chat_id: int,
    panel_msg_id: int,
    target_chat_id: int,
    target_title: str,
    media_type: str | None,
    media_file_id: str | None,
    caption: str,
    reply_markup: list[list[dict]] | None,
):
    """Entry point called from post_editor.py's '⏰ Schedule Post' button."""
    await client.mongodb.add_saved_schedule_channel(target_chat_id, target_title)
    draft = {
        "state": "pick_channels",
        "targets": {target_chat_id: target_title},
        "media_type": media_type,
        "media_file_id": media_file_id,
        "caption": caption,
        "reply_markup": reply_markup,
        "scheduled_time_utc": None,
        "auto_pin": False,
        "silent": False,
        "panel_msg_id": panel_msg_id,
        "reschedule_job_id": None,
        "ts": time.monotonic(),
    }
    _SCHED_DRAFTS[user_id] = draft
    await _render_channel_picker(client, chat_id, draft)


@Client.on_message(filters.command("schedule") & filters.private)
async def schedule_command(client: Client, message: Message):
    user_id = message.from_user.id
    if not _is_admin(client, user_id):
        return await message.reply("<b>✕ ᴏɴʟʏ ᴀᴅᴍɪɴs ᴄᴀɴ sᴄʜᴇᴅᴜʟᴇ ᴘᴏsᴛs.</b>")

    draft = {
        "state": "await_content",
        "targets": {},
        "media_type": None,
        "media_file_id": None,
        "caption": "",
        "reply_markup": None,
        "scheduled_time_utc": None,
        "auto_pin": False,
        "silent": False,
        "panel_msg_id": None,
        "reschedule_job_id": None,
        "ts": time.monotonic(),
    }
    _SCHED_DRAFTS[user_id] = draft
    sent = await send_styled_message(
        message.chat.id,
        (
            "<b>⏰ ɴᴇᴡ sᴄʜᴇᴅᴜʟᴇᴅ ᴘᴏsᴛ</b>\n\n"
            "<blockquote>"
            "› sᴇɴᴅ ᴛʜᴇ <b>ᴘᴏsᴛ</b> ʏᴏᴜ ᴡᴀɴᴛ ᴛᴏ sᴄʜᴇᴅᴜʟᴇ (ᴛᴇxᴛ, ᴘʜᴏᴛᴏ, ᴠɪᴅᴇᴏ, ᴏʀ ᴅᴏᴄᴜᴍᴇɴᴛ).\n"
            "› ɪɴʟɪɴᴇ ʙᴜᴛᴛᴏɴs ᴏɴ ꜰᴏʀᴡᴀʀᴅᴇᴅ ᴘᴏsᴛs ᴀʀᴇ ᴘʀᴇsᴇʀᴠᴇᴅ ᴀᴜᴛᴏᴍᴀᴛɪᴄᴀʟʟʏ."
            "</blockquote>"
        ),
        [[api_btn("✕ ᴄᴀɴᴄᴇʟ", callback_data="sched:cancel", style="danger")]],
    )
    if sent and isinstance(sent, dict) and sent.get("result"):
        draft["panel_msg_id"] = sent["result"]["message_id"]


async def _render_queue_page(client: Client, chat_id: int, page: int = 0, edit_msg_id: int | None = None):
    total = await client.mongodb.count_pending_scheduled_posts()
    jobs = await client.mongodb.get_pending_scheduled_posts(skip=page * _PER_PAGE, limit=_PER_PAGE)

    if not jobs:
        text = "<b>⏰ sᴄʜᴇᴅᴜʟᴇᴅ ᴘᴏsᴛs ǫᴜᴇᴜᴇ</b>\n\n<blockquote><i>ɴᴏ ᴘᴇɴᴅɪɴɢ sᴄʜᴇᴅᴜʟᴇᴅ ᴘᴏsᴛs.</i></blockquote>"
        kb = [[api_btn("✕ ᴄʟᴏsᴇ", callback_data="sched:close_q", style="danger")]]
    else:
        lines = []
        kb = []
        for idx, job in enumerate(jobs, start=page * _PER_PAGE + 1):
            ist_str = _fmt_ist(job["scheduled_time_utc"])
            ch_count = len(job.get("target_chat_ids", []))
            lines.append(f"<b>{idx}.</b> <code>{ist_str}</code> — {ch_count} ᴄʜᴀɴɴᴇʟ(s)")
            kb.append([api_btn(f"#{idx} • {ist_str[:16]}", callback_data=f"sched:view:{job['job_id']}:{page}", style="primary")])

        nav = []
        if page > 0:
            nav.append(api_btn("‹ ᴘʀᴇᴠ", callback_data=f"sched:qpage:{page - 1}", style="primary"))
        if (page + 1) * _PER_PAGE < total:
            nav.append(api_btn("ɴᴇxᴛ ›", callback_data=f"sched:qpage:{page + 1}", style="primary"))
        if nav:
            kb.append(nav)
        kb.append([api_btn("✕ ᴄʟᴏsᴇ", callback_data="sched:close_q", style="danger")])

        text = (
            f"<b>⏰ sᴄʜᴇᴅᴜʟᴇᴅ ǫᴜᴇᴜᴇ ({total} ᴘᴇɴᴅɪɴɢ)</b>\n\n"
            "<blockquote>" + "\n".join(lines) + "</blockquote>\n\n"
            "› ᴛᴀᴘ ᴀ ᴘᴏsᴛ ʙᴇʟᴏᴡ ᴛᴏ ᴍᴀɴᴀɢᴇ ɪᴛ."
        )

    if edit_msg_id and await edit_styled_text(chat_id, edit_msg_id, text, kb):
        return
    await send_styled_message(chat_id, text, kb)


@Client.on_message(filters.command("scheduled") & filters.private)
async def scheduled_queue_command(client: Client, message: Message):
    if not _is_admin(client, message.from_user.id):
        return await message.reply("<b>✕ ᴏɴʟʏ ᴀᴅᴍɪɴs ᴄᴀɴ ᴠɪᴇᴡ sᴄʜᴇᴅᴜʟᴇᴅ ᴘᴏsᴛs.</b>")
    await _render_queue_page(client, message.chat.id, page=0)


@Client.on_callback_query(filters.regex(r"^sched:"))
async def scheduler_callbacks(client: Client, query: CallbackQuery):
    user_id = query.from_user.id
    if not _is_admin(client, user_id):
        return await query.answer("Admin only!", show_alert=True)

    parts = query.data.split(":")
    action = parts[1]
    chat_id = query.message.chat.id
    msg_id = query.message.id

    if action == "close_q":
        await query.answer("Closed")
        try:
            await query.message.delete()
        except Exception:
            pass
        return

    if action == "cancel":
        _SCHED_DRAFTS.pop(user_id, None)
        await query.answer("Cancelled")
        await edit_styled_text(chat_id, msg_id, "<b>✕ sᴄʜᴇᴅᴜʟɪɴɢ ᴄᴀɴᴄᴇʟʟᴇᴅ.</b>", [])
        return

    if action == "qpage":
        page = int(parts[2])
        await query.answer()
        await _render_queue_page(client, chat_id, page=page, edit_msg_id=msg_id)
        return

    if action == "view":
        job_id, page = parts[2], int(parts[3])
        job = await client.mongodb.get_scheduled_post(job_id)
        if not job or job.get("status") != "pending":
            await query.answer("Post no longer pending.", show_alert=True)
            return await _render_queue_page(client, chat_id, page=page, edit_msg_id=msg_id)

        plain_cap = re.sub(r"<[^>]+>", "", job.get("caption", "")).strip()
        cap_preview = html.escape(plain_cap[:150] + ("..." if len(plain_cap) > 150 else "")) or "(empty)"
        text = (
            "<b>⏰ sᴄʜᴇᴅᴜʟᴇᴅ ᴘᴏsᴛ ᴅᴇᴛᴀɪʟs</b>\n\n"
            "<blockquote>"
            f"› <b>ᴊᴏʙ ɪᴅ :</b> <code>{job_id}</code>\n"
            f"› <b>ᴛɪᴍᴇ (ɪsᴛ) :</b> <code>{_fmt_ist(job['scheduled_time_utc'])}</code>\n"
            f"› <b>ᴄʜᴀɴɴᴇʟs :</b> {len(job.get('target_chat_ids', []))}\n"
            f"› <b>ᴘɪɴ :</b> {'✓' if job.get('auto_pin') else '✕'} | <b>sɪʟᴇɴᴛ :</b> {'✓' if job.get('silent') else '✕'}\n"
            f"› <b>ᴄᴀᴘᴛɪᴏɴ :</b> <code>{cap_preview}</code>"
            "</blockquote>"
        )
        kb = [
            [
                api_btn("🚀 ᴘᴏsᴛ ɴᴏᴡ", callback_data=f"sched:postnow:{job_id}:{page}", style="success"),
                api_btn("🕒 ʀᴇsᴄʜᴇᴅᴜʟᴇ", callback_data=f"sched:resched:{job_id}:{page}", style="primary"),
            ],
            [
                api_btn("🗑 ᴅᴇʟᴇᴛᴇ", callback_data=f"sched:del:{job_id}:{page}", style="danger"),
                api_btn("‹ ʙᴀᴄᴋ", callback_data=f"sched:qpage:{page}", style="primary"),
            ],
        ]
        await query.answer()
        await edit_styled_text(chat_id, msg_id, text, kb)
        return

    if action == "postnow":
        job_id, page = parts[2], int(parts[3])
        job = await client.mongodb.get_scheduled_post(job_id)
        if not job or job.get("status") != "pending":
            await query.answer("Already processed.", show_alert=True)
            return await _render_queue_page(client, chat_id, page=page, edit_msg_id=msg_id)
        await query.answer("Publishing now...")
        await publish_scheduled_post(client, job)
        await _render_queue_page(client, chat_id, page=page, edit_msg_id=msg_id)
        return

    if action == "del":
        job_id, page = parts[2], int(parts[3])
        await client.mongodb.delete_scheduled_post(job_id)
        await query.answer("Deleted from queue")
        await _render_queue_page(client, chat_id, page=page, edit_msg_id=msg_id)
        return

    if action == "resched":
        job_id, page = parts[2], int(parts[3])
        _SCHED_DRAFTS[user_id] = {
            "state": "pick_time",
            "reschedule_job_id": job_id,
            "return_page": page,
            "panel_msg_id": msg_id,
            "ts": time.monotonic(),
        }
        await query.answer()
        await _render_time_picker(chat_id, _SCHED_DRAFTS[user_id])
        return

    if action == "back_queue":
        draft = _SCHED_DRAFTS.pop(user_id, None) or {}
        await query.answer()
        await _render_queue_page(client, chat_id, page=draft.get("return_page", 0), edit_msg_id=msg_id)
        return

    # Draft-dependent actions
    draft = _get_draft(user_id)
    if not draft:
        return await query.answer("Session expired. Start again with /schedule.", show_alert=True)
    draft["panel_msg_id"] = msg_id

    if action == "step_ch":
        draft["state"] = "pick_channels"
        await query.answer()
        await _render_channel_picker(client, chat_id, draft)
    elif action == "togch":
        cid = int(parts[2])
        saved = await client.mongodb.get_saved_schedule_channels()
        if cid in draft["targets"]:
            draft["targets"].pop(cid, None)
        else:
            draft["targets"][cid] = saved.get(str(cid), str(cid))
        await query.answer()
        await _render_channel_picker(client, chat_id, draft)
    elif action == "addch":
        draft["state"] = "await_channel"
        await query.answer()
        await edit_styled_text(
            chat_id, msg_id,
            "<b>+ ᴀᴅᴅ ᴛᴀʀɢᴇᴛ ᴄʜᴀɴɴᴇʟ</b>\n\n<blockquote>› sᴇɴᴅ <b>ᴄʜᴀɴɴᴇʟ ɪᴅ</b> (<code>-100...</code>), <b>@ᴜsᴇʀɴᴀᴍᴇ</b>, ᴏʀ <b>ꜰᴏʀᴡᴀʀᴅ</b> ᴀ ᴘᴏsᴛ ꜰʀᴏᴍ ɪᴛ.</blockquote>",
            [[api_btn("‹ ʙᴀᴄᴋ", callback_data="sched:step_ch", style="primary")]],
        )
    elif action == "step_time":
        draft["state"] = "pick_time"
        await query.answer()
        await _render_time_picker(chat_id, draft)
    elif action == "preset":
        preset = parts[2]
        now_ist = datetime.now(IST)
        if preset == "today2130":
            dt_ist = now_ist.replace(hour=21, minute=30, second=0, microsecond=0)
            if dt_ist <= now_ist:
                return await query.answer("Today 9:30 PM has already passed!", show_alert=True)
        elif preset == "tom2130":
            dt_ist = (now_ist + timedelta(days=1)).replace(hour=21, minute=30, second=0, microsecond=0)
        elif preset == "plus1h":
            dt_ist = now_ist + timedelta(hours=1)
        else:
            dt_ist = now_ist + timedelta(hours=6)

        utc_dt = dt_ist.astimezone(timezone.utc).replace(tzinfo=None)
        if draft.get("reschedule_job_id"):
            await client.mongodb.update_scheduled_post(draft["reschedule_job_id"], {"scheduled_time_utc": utc_dt})
            page = draft.get("return_page", 0)
            _SCHED_DRAFTS.pop(user_id, None)
            await query.answer("Rescheduled!")
            return await _render_queue_page(client, chat_id, page=page, edit_msg_id=msg_id)

        draft["scheduled_time_utc"] = utc_dt
        draft["state"] = "preview"
        await query.answer()
        await _render_preview(chat_id, draft)
    elif action == "custom_time":
        draft["state"] = "await_time"
        await query.answer()
        await edit_styled_text(
            chat_id, msg_id,
            (
                "<b>✍ ᴄᴜsᴛᴏᴍ ᴅᴀᴛᴇ &amp; ᴛɪᴍᴇ (ɪsᴛ)</b>\n\n"
                "<blockquote>"
                "› sᴇɴᴅ ɪɴ 24-ʜᴏᴜʀ ɪsᴛ ꜰᴏʀᴍᴀᴛ:\n"
                "• <code>DD-MM-YYYY HH:MM</code> (ᴇ.ɢ. <code>15-12-2026 21:30</code>)\n"
                "• <code>DD-MM HH:MM</code> (ᴇ.ɢ. <code>15-12 21:30</code>)"
                "</blockquote>"
            ),
            [[api_btn("‹ ʙᴀᴄᴋ", callback_data="sched:step_time", style="primary")]],
        )
    elif action == "tog_pin":
        draft["auto_pin"] = not draft["auto_pin"]
        await query.answer()
        await _render_preview(chat_id, draft)
    elif action == "tog_silent":
        draft["silent"] = not draft["silent"]
        await query.answer()
        await _render_preview(chat_id, draft)
    elif action == "confirm":
        job_id = uuid.uuid4().hex[:8]
        job_doc = {
            "job_id": job_id,
            "admin_id": user_id,
            "target_chat_ids": list(draft["targets"].keys()),
            "media_type": draft.get("media_type"),
            "media_file_id": draft.get("media_file_id"),
            "caption": draft.get("caption", ""),
            "parse_mode": "HTML",
            "reply_markup": draft.get("reply_markup"),
            "scheduled_time_utc": draft["scheduled_time_utc"],
            "auto_pin": draft["auto_pin"],
            "silent": draft["silent"],
            "status": "pending",
            "created_at": datetime.utcnow(),
        }
        await client.mongodb.create_scheduled_post(job_doc)
        ist_str = _fmt_ist(draft["scheduled_time_utc"])
        _SCHED_DRAFTS.pop(user_id, None)
        await query.answer("Scheduled!")
        await edit_styled_text(
            chat_id, msg_id,
            (
                "<b>✓ ᴘᴏsᴛ sᴄʜᴇᴅᴜʟᴇᴅ sᴜᴄᴄᴇssꜰᴜʟʟʏ</b>\n\n"
                "<blockquote>"
                f"› <b>ᴊᴏʙ ɪᴅ :</b> <code>{job_id}</code>\n"
                f"› <b>ᴛɪᴍᴇ (ɪsᴛ) :</b> <code>{ist_str}</code>\n"
                "› ᴜsᴇ <code>/scheduled</code> ᴀɴʏᴛɪᴍᴇ ᴛᴏ ᴍᴀɴᴀɢᴇ ᴛʜᴇ ǫᴜᴇᴜᴇ."
                "</blockquote>"
            ),
            [[api_btn("⏰ ᴠɪᴇᴡ ǫᴜᴇᴜᴇ", callback_data="sched:qpage:0", style="primary")]],
        )


@Client.on_message(filters.private & ~filters.regex(r"^/"), group=1)
async def scheduler_input_handler(client: Client, message: Message):
    user_id = message.from_user.id
    draft = _get_draft(user_id)
    if not draft:
        return

    state = draft.get("state")

    if state == "await_content":
        if message.photo:
            draft["media_type"] = "photo"
            draft["media_file_id"] = message.photo.file_id
            draft["caption"] = message.caption.html if message.caption else ""
        elif message.video:
            draft["media_type"] = "video"
            draft["media_file_id"] = message.video.file_id
            draft["caption"] = message.caption.html if message.caption else ""
        elif message.document:
            draft["media_type"] = "document"
            draft["media_file_id"] = message.document.file_id
            draft["caption"] = message.caption.html if message.caption else ""
        elif message.text:
            draft["media_type"] = None
            draft["media_file_id"] = None
            draft["caption"] = message.text.html
        else:
            await message.reply("<b>✕ sᴇɴᴅ ᴛᴇxᴛ, ᴘʜᴏᴛᴏ, ᴠɪᴅᴇᴏ, ᴏʀ ᴅᴏᴄᴜᴍᴇɴᴛ.</b>")
            message.stop_propagation()
            return

        # Preserve existing inline buttons if present
        if message.reply_markup and getattr(message.reply_markup, "inline_keyboard", None):
            rows = []
            for row in message.reply_markup.inline_keyboard:
                r = [api_btn(b.text, url=b.url, style="primary") for b in row if b.url]
                if r:
                    rows.append(r)
            draft["reply_markup"] = rows or None

        draft["state"] = "pick_channels"
        await _render_channel_picker(client, message.chat.id, draft)
        message.stop_propagation()
        return

    if state == "await_channel":
        raw_chat = None
        if message.forward_from_chat and message.forward_from_chat.type == ChatType.CHANNEL:
            raw_chat = message.forward_from_chat.id
        elif message.text:
            t = message.text.strip()
            raw_chat = int(t) if t.lstrip("-").isdigit() else t

        if not raw_chat:
            await message.reply("<b>✕ sᴇɴᴅ ᴀ ᴠᴀʟɪᴅ ᴄʜᴀɴɴᴇʟ ɪᴅ, @ᴜsᴇʀɴᴀᴍᴇ, ᴏʀ ꜰᴏʀᴡᴀʀᴅ ᴀ ᴄʜᴀɴɴᴇʟ ᴘᴏsᴛ.</b>")
            message.stop_propagation()
            return

        ok, cid, title, err = await _verify_channel_post_rights(client, raw_chat)
        if not ok:
            await message.reply(f"<b>✕ {err}</b>")
            message.stop_propagation()
            return

        await client.mongodb.add_saved_schedule_channel(cid, title)
        draft["targets"][cid] = title
        draft["state"] = "pick_channels"
        await _render_channel_picker(client, message.chat.id, draft, status=f"ᴀᴅᴅᴇᴅ {html.escape(title)}")
        message.stop_propagation()
        return

    if state == "await_time":
        utc_dt, err = _parse_custom_ist(message.text or "")
        if err:
            await message.reply(f"<b>✕ {err}</b>")
            message.stop_propagation()
            return

        if draft.get("reschedule_job_id"):
            await client.mongodb.update_scheduled_post(draft["reschedule_job_id"], {"scheduled_time_utc": utc_dt})
            page = draft.get("return_page", 0)
            panel_id = draft.get("panel_msg_id")
            _SCHED_DRAFTS.pop(user_id, None)
            await _render_queue_page(client, message.chat.id, page=page, edit_msg_id=panel_id)
            message.stop_propagation()
            return

        draft["scheduled_time_utc"] = utc_dt
        draft["state"] = "preview"
        await _render_preview(message.chat.id, draft)
        message.stop_propagation()
        return