import asyncio
import html
from datetime import datetime, timezone, timedelta

from pyrogram import Client
from pyrogram.errors import FloodWait
from pyrogram.types import InlineKeyboardMarkup, InlineKeyboardButton

from helper.bot_api import _post_detailed

IST = timezone(timedelta(hours=5, minutes=30))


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


def _build_post_link(chat_id: int, msg_id: int, username: str | None = None) -> str:
    if username:
        return f"https://t.me/{username}/{msg_id}"
    internal_id = str(chat_id).replace("-100", "", 1)
    return f"https://t.me/c/{internal_id}/{msg_id}"


async def _send_to_single_channel(
    client: Client,
    chat_id: int,
    media_type: str | None,
    media_file_id: str | None,
    caption: str,
    keyboard: list[list[dict]] | None,
    silent: bool,
) -> tuple[bool, int | None, str]:
    """Sends post via Bot API (preserving colored buttons) with Pyrogram fallback."""
    reply_markup = {"inline_keyboard": keyboard} if keyboard else None

    if media_type == "photo" and media_file_id:
        payload = {
            "chat_id": chat_id,
            "photo": media_file_id,
            "caption": caption,
            "parse_mode": "HTML",
            "disable_notification": silent,
        }
        if reply_markup:
            payload["reply_markup"] = reply_markup
        ok, res, err = await _post_detailed("sendPhoto", payload)
    elif media_type == "video" and media_file_id:
        payload = {
            "chat_id": chat_id,
            "video": media_file_id,
            "caption": caption,
            "parse_mode": "HTML",
            "disable_notification": silent,
        }
        if reply_markup:
            payload["reply_markup"] = reply_markup
        ok, res, err = await _post_detailed("sendVideo", payload)
    elif media_type == "document" and media_file_id:
        payload = {
            "chat_id": chat_id,
            "document": media_file_id,
            "caption": caption,
            "parse_mode": "HTML",
            "disable_notification": silent,
        }
        if reply_markup:
            payload["reply_markup"] = reply_markup
        ok, res, err = await _post_detailed("sendDocument", payload)
    else:
        payload = {
            "chat_id": chat_id,
            "text": caption,
            "parse_mode": "HTML",
            "link_preview_options": {"is_disabled": True},
            "disable_notification": silent,
        }
        if reply_markup:
            payload["reply_markup"] = reply_markup
        ok, res, err = await _post_detailed("sendMessage", payload)

    if ok and res:
        return True, res.get("message_id"), ""

    # Pyrogram fallback (handles FloodWait cleanly)
    pyro_markup = _to_pyrogram_markup(keyboard)
    for _ in range(2):
        try:
            if media_type == "photo" and media_file_id:
                sent = await client.send_photo(
                    chat_id, media_file_id, caption=caption,
                    reply_markup=pyro_markup, disable_notification=silent,
                )
            elif media_type == "video" and media_file_id:
                sent = await client.send_video(
                    chat_id, media_file_id, caption=caption,
                    reply_markup=pyro_markup, disable_notification=silent,
                )
            elif media_type == "document" and media_file_id:
                sent = await client.send_document(
                    chat_id, media_file_id, caption=caption,
                    reply_markup=pyro_markup, disable_notification=silent,
                )
            else:
                sent = await client.send_message(
                    chat_id, caption, reply_markup=pyro_markup,
                    disable_web_page_preview=True, disable_notification=silent,
                )
            return True, sent.id, ""
        except FloodWait as fw:
            await asyncio.sleep(fw.value + 2)
        except Exception as e:
            return False, None, str(e)

    return False, None, err or "Unknown error"


async def publish_scheduled_post(client: Client, job: dict) -> tuple[bool, list[str], list[str]]:
    """Publishes a scheduled job to all target_chat_ids, updates MongoDB, and notifies admin."""
    job_id = job["job_id"]
    admin_id = job["admin_id"]
    targets = job.get("target_chat_ids", [])
    media_type = job.get("media_type")
    media_file_id = job.get("media_file_id")
    caption = job.get("caption", "")
    keyboard = job.get("reply_markup")
    auto_pin = bool(job.get("auto_pin", False))
    silent = bool(job.get("silent", False))

    sent_links = []
    errors = []

    for chat_id in targets:
        ok, msg_id, err = await _send_to_single_channel(
            client, chat_id, media_type, media_file_id, caption, keyboard, silent
        )
        if ok and msg_id:
            username = None
            title = str(chat_id)
            try:
                chat = await client.get_chat(chat_id)
                username = getattr(chat, "username", None)
                title = chat.title or title
            except Exception:
                pass

            if auto_pin:
                try:
                    await client.pin_chat_message(chat_id, msg_id, disable_notification=silent)
                except Exception as pin_err:
                    client.LOGGER(__name__, client.name).warning(
                        f"Auto-pin failed for job {job_id} in {chat_id}: {pin_err}"
                    )

            link = _build_post_link(chat_id, msg_id, username)
            sent_links.append(f"• <a href='{link}'>{html.escape(title)}</a>")
        else:
            errors.append(f"• <code>{chat_id}</code>: <code>{html.escape(err)}</code>")

    if sent_links and not errors:
        status = "sent"
    elif sent_links and errors:
        status = "sent"
    else:
        status = "failed"

    await client.mongodb.update_scheduled_post(job_id, {
        "status": status,
        "sent_at_utc": datetime.utcnow(),
        "error": "; ".join(errors) if errors else "",
    })

    # Notify admin
    now_ist = datetime.now(IST).strftime("%d-%m-%Y %I:%M %p IST")
    if status == "sent":
        note = (
            "<b>✦ sᴄʜᴇᴅᴜʟᴇᴅ ᴘᴏsᴛ ᴘᴜʙʟɪsʜᴇᴅ</b>\n\n"
            "<blockquote>"
            f"› <b>ᴊᴏʙ ɪᴅ :</b> <code>{job_id}</code>\n"
            f"› <b>ᴛɪᴍᴇ :</b> {now_ist}\n"
            f"› <b>ᴘɪɴ :</b> {'✓ ᴏɴ' if auto_pin else '✕ ᴏꜰꜰ'} | "
            f"<b>sɪʟᴇɴᴛ :</b> {'✓ ᴏɴ' if silent else '✕ ᴏꜰꜰ'}"
            "</blockquote>\n\n"
            "<b>❖ ᴘᴜʙʟɪsʜᴇᴅ ʟɪɴᴋs :</b>\n" + "\n".join(sent_links)
        )
        if errors:
            note += "\n\n<b>✕ ᴘᴀʀᴛɪᴀʟ ᴇʀʀᴏʀs :</b>\n" + "\n".join(errors)
    else:
        note = (
            "<b>✕ sᴄʜᴇᴅᴜʟᴇᴅ ᴘᴏsᴛ ꜰᴀɪʟᴇᴅ</b>\n\n"
            "<blockquote>"
            f"› <b>ᴊᴏʙ ɪᴅ :</b> <code>{job_id}</code>\n"
            f"› <b>ᴛɪᴍᴇ :</b> {now_ist}"
            "</blockquote>\n\n"
            "<b>✦ ᴇʀʀᴏʀs :</b>\n" + "\n".join(errors)
        )

    try:
        await client.send_message(admin_id, note, disable_web_page_preview=True)
    except Exception:
        pass

    return status == "sent", sent_links, errors


async def scheduler_loop(client: Client, interval_sec: int = 30):
    """Restart-proof background worker: polls MongoDB every 30s for due pending posts."""
    client.LOGGER(__name__, client.name).info("Post Scheduler worker started (30s interval).")
    while True:
        try:
            now_utc = datetime.utcnow()
            due_jobs = await client.mongodb.get_due_scheduled_posts(now_utc)
            for job in due_jobs:
                try:
                    await publish_scheduled_post(client, job)
                except Exception as job_err:
                    client.LOGGER(__name__, client.name).error(
                        f"Scheduler job {job.get('job_id')} crashed: {job_err}"
                    )
                    await client.mongodb.update_scheduled_post(
                        job["job_id"], {"status": "failed", "error": str(job_err)}
                    )
        except asyncio.CancelledError:
            client.LOGGER(__name__, client.name).info("Post Scheduler worker stopped.")
            break
        except Exception as e:
            client.LOGGER(__name__, client.name).error(f"Scheduler loop error: {e}")

        await asyncio.sleep(interval_sec)