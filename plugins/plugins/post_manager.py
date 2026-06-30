import asyncio
import uuid
from pyrogram import Client, filters
from pyrogram.types import Message, InlineKeyboardMarkup, InlineKeyboardButton, CallbackQuery, InputMediaPhoto
from pyrogram.errors import FloodWait
from helper.helper_func import encode

CATEGORIES = {
    "ANIME": "🎌 Anime",
    "MANHWA": "📖 Manhwa",
    "H_MANHWA": "🔞 H-Manhwa",
    "MOVIES": "🎬 Movies",
    "TVSHOWS": "📺 TV Shows",
    "TECH": "💻 Tech",
    "EDITING": "✂️ Editing",
    "CUSTOM": "📝 Custom",
}

_pending_groups = {}
DEBOUNCE_SECONDS = 3

# ★ NAYA — Edit flow ke liye admin ka temporary state RAM me
# Structure: { admin_id: {"step": ..., "batch_id": ..., "channel_id": ..., "field": ...} }
_edit_states = {}


def _get_monitored_channels(client: Client) -> set:
    monitored = set()

    primary = getattr(client, "db", None)
    if primary:
        try:
            monitored.add(int(primary))
        except (TypeError, ValueError):
            pass

    primary2 = getattr(client, "primary_db_channel", None)
    if primary2:
        try:
            monitored.add(int(primary2))
        except (TypeError, ValueError):
            pass

    db_channels = getattr(client, "db_channels", {}) or {}
    for channel_id_str, channel_data in db_channels.items():
        if channel_data.get("is_active", True):
            try:
                monitored.add(int(channel_id_str))
            except (TypeError, ValueError):
                continue

    return monitored


async def _generate_batch_link(client: Client, channel_id: int, first_msg_id: int, last_msg_id: int) -> str:
    converted_first = first_msg_id * abs(channel_id)
    if first_msg_id == last_msg_id:
        string = f"get-{converted_first}"
    else:
        converted_last = last_msg_id * abs(channel_id)
        string = f"get-{converted_first}-{converted_last}"
    base64_string = await encode(string)
    return f"https://t.me/{client.username}?start={base64_string}"


def _build_preview_text(batch_id: str, file_count: int, first_message: Message) -> str:
    caption_preview = ""
    if first_message.caption:
        text = first_message.caption
        caption_preview = text[:150] + ("…" if len(text) > 150 else "")
    elif first_message.text:
        text = first_message.text
        caption_preview = text[:150] + ("…" if len(text) > 150 else "")

    lines = [
        "<blockquote>🆕 ɴᴀʏᴀ ʙᴀᴛᴄʜ ᴅᴇᴛᴇᴄᴛ ʜᴜᴀ!</blockquote>",
        "",
        f"📦 ꜰɪʟᴇs: <code>{file_count}</code>",
    ]
    if caption_preview:
        lines.append(f"📝 ᴘʀᴇᴠɪᴇᴡ: {caption_preview}")
    lines.append("")
    lines.append("⬇️ ᴀᴀɢᴇ ʙᴀᴅʜɴᴇ ᴋᴇ ʟɪʏᴇ ᴄᴀᴛᴇɢᴏʀʏ ᴄʜᴜɴᴏ:")
    return "\n".join(lines)


def _build_category_buttons(batch_id: str) -> InlineKeyboardMarkup:
    buttons = []
    row = []
    for key, label in CATEGORIES.items():
        row.append(InlineKeyboardButton(label, callback_data=f"pm_cat#{batch_id}#{key}"))
        if len(row) == 2:
            buttons.append(row)
            row = []
    if row:
        buttons.append(row)
    buttons.append([InlineKeyboardButton("❌ ᴄᴀɴᴄᴇʟ", callback_data=f"pm_cancel#{batch_id}")])
    return InlineKeyboardMarkup(buttons)


async def _notify_admins(client: Client, batch_id: str, first_message: Message, file_count: int):
    admins = getattr(client, "admins", [])
    if not admins:
        client.LOGGER(__name__, client.name).warning(
            f"[post_manager] Batch {batch_id} detect hua but admins list khaali hai!"
        )
        return

    text = _build_preview_text(batch_id, file_count, first_message)
    markup = _build_category_buttons(batch_id)

    for admin_id in admins:
        try:
            if first_message.photo or first_message.video or first_message.document:
                await first_message.copy(chat_id=admin_id, caption=text, reply_markup=markup)
            else:
                await client.send_message(chat_id=admin_id, text=text, reply_markup=markup)
        except Exception as e:
            client.LOGGER(__name__, client.name).warning(
                f"[post_manager] Admin {admin_id} ko notify karne me error: {e}"
            )


async def _finalize_batch(client: Client, media_group_id):
    await asyncio.sleep(DEBOUNCE_SECONDS)

    group = _pending_groups.pop(media_group_id, None)
    if not group:
        return

    messages: list = group["messages"]
    if not messages:
        return

    messages.sort(key=lambda m: m.id)
    first_message = messages[0]
    last_message = messages[-1]
    channel_id = first_message.chat.id

    batch_id = str(uuid.uuid4())[:8]
    file_ids = [m.id for m in messages]

    link = await _generate_batch_link(client, channel_id, first_message.id, last_message.id)

    db = getattr(client, "mongodb", None)
    if db:
        await db.save_recent_batch(batch_id, {
            "channel_id": channel_id,
            "message_ids": file_ids,
            "first_msg_id": first_message.id,
            "last_msg_id": last_message.id,
            "file_count": len(messages),
            "link": link,
            "status": "pending",
            "category": None,
            "selected_channels": [],
        })

    await _notify_admins(client, batch_id, first_message, len(messages))


@Client.on_message(filters.channel)
async def detect_new_batch(client: Client, message: Message):
    monitored_channels = _get_monitored_channels(client)

    client.LOGGER(__name__, client.name).info(
        f"[post_manager] MSG from {message.chat.id} | Monitored: {monitored_channels}"
    )

    if message.chat.id not in monitored_channels:
        return

    media_group_id = message.media_group_id

    if media_group_id:
        if media_group_id not in _pending_groups:
            _pending_groups[media_group_id] = {"messages": [], "task": None}
            task = asyncio.create_task(_finalize_batch(client, media_group_id))
            _pending_groups[media_group_id]["task"] = task
        _pending_groups[media_group_id]["messages"].append(message)
    else:
        fake_group_id = f"single_{message.chat.id}_{message.id}"
        _pending_groups[fake_group_id] = {"messages": [message], "task": None}
        asyncio.create_task(_finalize_batch(client, fake_group_id))


# ═══════════════════════════════════════════════════════════
# PART 2 — CATEGORY SELECT → CHANNEL SELECT → SEND → POST
# ═══════════════════════════════════════════════════════════

PLACEHOLDERS = ["title", "status", "episodes", "quality", "audio", "genres", "synopsis"]


def _build_channel_buttons(batch_id: str, category: str, channels: list, selected: list) -> InlineKeyboardMarkup:
    buttons = []
    for ch in channels:
        ch_id = ch["channel_id"]
        title = ch.get("title") or ch.get("name") or str(ch_id)
        mark = "✅" if ch_id in selected else "⬜"
        buttons.append([InlineKeyboardButton(
            f"{mark} {title}",
            callback_data=f"pm_ch#{batch_id}#{ch_id}"
        )])

    if not channels:
        buttons.append([InlineKeyboardButton(
            "⚠️ ɪs ᴄᴀᴛᴇɢᴏʀʏ ᴍᴇ ᴋᴏɪ ᴄʜᴀɴɴᴇʟ ɴᴀʜɪ",
            callback_data="pm_noop"
        )])

    footer = []
    if selected:
        footer.append(InlineKeyboardButton("✅ SEND", callback_data=f"pm_send#{batch_id}"))
    footer.append(InlineKeyboardButton("⬅️ ʙᴀᴄᴋ", callback_data=f"pm_back_cat#{batch_id}"))
    footer.append(InlineKeyboardButton("❌ ᴄᴀɴᴄᴇʟ", callback_data=f"pm_cancel#{batch_id}"))
    buttons.append(footer)
    return InlineKeyboardMarkup(buttons)


def _format_caption(template: str, batch_data: dict, link: str) -> str:
    if not template:
        template = "{title}"
    values = {key: batch_data.get(key, "") for key in PLACEHOLDERS}
    values["download_link"] = link
    try:
        return template.format(**values)
    except (KeyError, IndexError):
        result = template
        for key, val in values.items():
            result = result.replace("{" + key + "}", str(val))
        return result


@Client.on_callback_query(filters.regex(r"^pm_cat#"))
async def on_category_select(client: Client, cq: CallbackQuery):
    _, batch_id, category = cq.data.split("#")

    db = client.mongodb
    await db.update_recent_batch(batch_id, {"category": category})

    channels = await db.get_category_channels(category)
    label = CATEGORIES.get(category, category)

    text = (
        f"<blockquote>✓ ᴄᴀᴛᴇɢᴏʀʏ: {label}</blockquote>\n"
        f"⬇️ ᴄʜᴀɴɴᴇʟ(s) ᴄʜᴜɴᴏ:"
    )
    markup = _build_channel_buttons(batch_id, category, channels, [])

    try:
        if cq.message.caption is not None:
            await cq.message.edit_caption(text, reply_markup=markup)
        else:
            await cq.message.edit_text(text, reply_markup=markup)
    except Exception:
        pass
    await cq.answer()


@Client.on_callback_query(filters.regex(r"^pm_ch#"))
async def on_channel_toggle(client: Client, cq: CallbackQuery):
    _, batch_id, ch_id = cq.data.split("#")
    ch_id = int(ch_id)

    db = client.mongodb
    batch = await db.get_recent_batch(batch_id)
    category = batch.get("category")
    if not category:
        return await cq.answer("✗ Pehle category select karo!", show_alert=True)

    selected = batch.get("selected_channels", [])
    if ch_id in selected:
        selected.remove(ch_id)
    else:
        selected.append(ch_id)

    await db.update_recent_batch(batch_id, {"selected_channels": selected})
    channels = await db.get_category_channels(category)
    markup = _build_channel_buttons(batch_id, category, channels, selected)

    try:
        await cq.edit_message_reply_markup(markup)
    except Exception:
        pass
    await cq.answer()


@Client.on_callback_query(filters.regex(r"^pm_back_cat#"))
async def on_back_to_category(client: Client, cq: CallbackQuery):
    _, batch_id = cq.data.split("#")
    markup = _build_category_buttons(batch_id)
    try:
        if cq.message.caption is not None:
            await cq.message.edit_caption(
                "<blockquote>⬇️ ᴄᴀᴛᴇɢᴏʀʏ ᴄʜᴜɴᴏ:</blockquote>",
                reply_markup=markup
            )
        else:
            await cq.message.edit_text(
                "<blockquote>⬇️ ᴄᴀᴛᴇɢᴏʀʏ ᴄʜᴜɴᴏ:</blockquote>",
                reply_markup=markup
            )
    except Exception:
        pass
    await cq.answer()


@Client.on_callback_query(filters.regex(r"^pm_cancel#"))
async def on_cancel_batch(client: Client, cq: CallbackQuery):
    _, batch_id = cq.data.split("#")
    db = client.mongodb
    await db.delete_recent_batch(batch_id)
    try:
        if cq.message.caption is not None:
            await cq.message.edit_caption("<blockquote>❌ ᴄᴀɴᴄᴇʟʟᴇᴅ</blockquote>")
        else:
            await cq.message.edit_text("<blockquote>❌ ᴄᴀɴᴄᴇʟʟᴇᴅ</blockquote>")
    except Exception:
        pass
    await cq.answer("Cancelled")


@Client.on_callback_query(filters.regex(r"^pm_noop$"))
async def on_noop(client: Client, cq: CallbackQuery):
    await cq.answer("Settings me jaa kar pehle is category me channel add karo!", show_alert=True)


@Client.on_callback_query(filters.regex(r"^pm_send#"))
async def on_send_post(client: Client, cq: CallbackQuery):
    _, batch_id = cq.data.split("#")
    db = client.mongodb

    batch = await db.get_recent_batch(batch_id)
    if not batch:
        return await cq.answer("✗ Batch expire ho gaya ya already posted!", show_alert=True)

    category = batch.get("category")
    selected_channels = batch.get("selected_channels", [])
    link = batch.get("link")

    if not category or not selected_channels:
        return await cq.answer("✗ Category ya Channel select nahi hua!", show_alert=True)

    await cq.answer("⏳ Posting...")
    try:
        if cq.message.caption is not None:
            await cq.message.edit_caption("<blockquote>⏳ ᴘᴏsᴛɪɴɢ... ᴘʟᴇᴀsᴇ ᴡᴀɪᴛ</blockquote>")
        else:
            await cq.message.edit_text("<blockquote>⏳ ᴘᴏsᴛɪɴɢ... ᴘʟᴇᴀsᴇ ᴡᴀɪᴛ</blockquote>")
    except Exception:
        pass

    template = await db.get_post_template(category) or {}
    banner_file_id = template.get("banner_file_id") or ""
    caption_format = template.get("caption_format") or "{title}\n\n{synopsis}"
    caption = _format_caption(caption_format, batch, link)

    post_settings = await db.get_post_settings(category) or {}

    download_markup = InlineKeyboardMarkup([
        [InlineKeyboardButton("📥 ᴅᴏᴡɴʟᴏᴀᴅ", url=link)]
    ])

    posted_count = 0
    failed_channels = []
    channel_message_map = {}   # ★ NAYA — {channel_id_str: message_id}, edit feature ke liye

    for ch_id in selected_channels:
        try:
            if banner_file_id:
                sent_msg = await client.send_photo(
                    chat_id=ch_id,
                    photo=banner_file_id,
                    caption=caption,
                    reply_markup=download_markup,
                    disable_notification=not post_settings.get("notify", True),
                    protect_content=post_settings.get("protected", False),
                )
            else:
                sent_msg = await client.send_message(
                    chat_id=ch_id,
                    text=caption,
                    reply_markup=download_markup,
                    disable_notification=not post_settings.get("notify", True),
                    protect_content=post_settings.get("protected", False),
                )
            posted_count += 1
            channel_message_map[str(ch_id)] = sent_msg.id   # ★ NAYA
        except FloodWait as e:
            await asyncio.sleep(e.value if hasattr(e, "value") else e.x)
            try:
                if banner_file_id:
                    sent_msg = await client.send_photo(
                        chat_id=ch_id, photo=banner_file_id, caption=caption,
                        reply_markup=download_markup,
                        protect_content=post_settings.get("protected", False),
                    )
                else:
                    sent_msg = await client.send_message(
                        chat_id=ch_id, text=caption, reply_markup=download_markup,
                        protect_content=post_settings.get("protected", False),
                    )
                posted_count += 1
                channel_message_map[str(ch_id)] = sent_msg.id   # ★ NAYA
            except Exception as e2:
                failed_channels.append(str(ch_id))
                client.LOGGER(__name__, client.name).warning(f"[post_manager] Post failed {ch_id}: {e2}")
        except Exception as e:
            failed_channels.append(str(ch_id))
            client.LOGGER(__name__, client.name).warning(f"[post_manager] Post failed {ch_id}: {e}")

    await db.update_recent_batch(batch_id, {"status": "posted"})

    if channel_message_map:   # ★ NAYA — message ids save karo, edit feature ke liye zaroori
        await db.save_posted_message_ids(batch_id, channel_message_map)

    result_text = f"<blockquote>✓ ᴘᴏsᴛᴇᴅ ᴛᴏ {posted_count}/{len(selected_channels)} ᴄʜᴀɴɴᴇʟs!</blockquote>"
    if failed_channels:
        result_text += f"\n\n⚠️ ꜰᴀɪʟᴇᴅ: {', '.join(failed_channels)}"
    if channel_message_map:
        result_text += "\n\n💡 ᴇᴅɪᴛ ᴋᴀʀɴᴇ ᴋᴇ ʟɪʏᴇ ᴄʜᴀɴɴᴇʟ ᴋɪ ᴘᴏsᴛ ɪsᴇ ʙᴏᴛ ᴋᴏ ꜰᴏʀᴡᴀʀᴅ ᴋᴀʀ ᴅᴏ."

    try:
        if cq.message.caption is not None:
            await cq.message.edit_caption(result_text)
        else:
            await cq.message.edit_text(result_text)
    except Exception:
        pass


# ═══════════════════════════════════════════════════════════
# PART 3 — EDIT FEATURE (forward/reply se trigger, channel-wise alag)
# ═══════════════════════════════════════════════════════════
# Flow:
#   1. Admin channel se post FORWARD karta hai bot ko (private DM me)
#   2. Bot forward_from_chat + forward_from_message_id se batch dhundta hai
#   3. Edit menu dikhata hai — Caption / Banner / Button URL / Sab kuch
#   4. Admin jo bhi naya data bheje, sirf USI channel ki post update hoti hai
#      (baaki channels ki posts untouched rehti hain)

EDIT_FIELD_LABELS = {
    "title": "Title", "status": "Status", "episodes": "Episodes",
    "quality": "Quality", "audio": "Audio", "genres": "Genres", "synopsis": "Synopsis"
}


def _build_edit_menu(batch_id: str, channel_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("✏️ ᴄᴀᴘᴛɪᴏɴ ᴅᴀᴛᴀ", callback_data=f"pme_cap#{batch_id}#{channel_id}")],
        [InlineKeyboardButton("🖼 ʙᴀɴɴᴇʀ", callback_data=f"pme_ban#{batch_id}#{channel_id}")],
        [InlineKeyboardButton("🔗 ʙᴜᴛᴛᴏɴ ᴜʀʟ", callback_data=f"pme_url#{batch_id}#{channel_id}")],
        [InlineKeyboardButton("❌ ᴄᴀɴᴄᴇʟ", callback_data=f"pme_cancel#{batch_id}#{channel_id}")],
    ])


@Client.on_message(filters.private & filters.forwarded)
async def on_post_forwarded(client: Client, message: Message):
    """Admin ne channel se ek post forward ki — edit flow trigger karo."""
    admins = getattr(client, "admins", [])
    if message.from_user is None or message.from_user.id not in admins:
        return

    fwd_chat = message.forward_from_chat
    fwd_msg_id = message.forward_from_message_id
    if not fwd_chat or not fwd_msg_id:
        return  # User se forward hua hoga, channel se nahi — ignore

    channel_id = fwd_chat.id
    db = client.mongodb

    batch_id = await db.get_batch_id_by_message(channel_id, fwd_msg_id)
    if not batch_id:
        return await message.reply(
            "<blockquote>✗ ʏᴇ ᴘᴏsᴛ ʙᴏᴛ ᴋᴇ ʀᴇᴄᴏʀᴅs ᴍᴇ ɴᴀʜɪ ᴍɪʟɪ।</blockquote>\n"
            "Sirf wahi posts edit ho sakti hain jo Post Manager se bheji gayi thi."
        )

    batch = await db.get_recent_batch(batch_id)
    title = batch.get("title", "N/A")

    await message.reply(
        f"<blockquote>✏️ ᴘᴏsᴛ ᴇᴅɪᴛ</blockquote>\n\n"
        f"📦 Title: <b>{title}</b>\n"
        f"📡 Channel: <code>{channel_id}</code>\n\n"
        f"Kya edit karna hai?",
        reply_markup=_build_edit_menu(batch_id, channel_id)
    )


@Client.on_callback_query(filters.regex(r"^pme_cap#"))
async def on_edit_caption_start(client: Client, cq: CallbackQuery):
    _, batch_id, channel_id = cq.data.split("#")
    admin_id = cq.from_user.id

    db = client.mongodb
    batch = await db.get_recent_batch(batch_id)
    current = "\n".join(f"{k}: {batch.get(k, '')}" for k in PLACEHOLDERS)

    _edit_states[admin_id] = {
        "step": "awaiting_caption",
        "batch_id": batch_id,
        "channel_id": int(channel_id)
    }

    await cq.message.edit_text(
        f"<blockquote>✏️ ᴄᴀᴘᴛɪᴏɴ ᴇᴅɪᴛ</blockquote>\n\n"
        f"Current data:\n<code>{current}</code>\n\n"
        f"Naya data isi format me bhejo (sirf jo change karna hai wahi likho):\n\n"
        f"<code>title: ...\nstatus: ...\nepisodes: ...\nquality: ...\naudio: ...\ngenres: ...\nsynopsis: ...</code>"
    )
    await cq.answer()


@Client.on_callback_query(filters.regex(r"^pme_ban#"))
async def on_edit_banner_start(client: Client, cq: CallbackQuery):
    _, batch_id, channel_id = cq.data.split("#")
    admin_id = cq.from_user.id

    _edit_states[admin_id] = {
        "step": "awaiting_banner",
        "batch_id": batch_id,
        "channel_id": int(channel_id)
    }

    await cq.message.edit_text("<blockquote>🖼 ɴᴀʏᴀ ʙᴀɴɴᴇʀ ᴘʜᴏᴛᴏ ʙʜᴇᴊᴏ:</blockquote>")
    await cq.answer()


@Client.on_callback_query(filters.regex(r"^pme_url#"))
async def on_edit_url_start(client: Client, cq: CallbackQuery):
    _, batch_id, channel_id = cq.data.split("#")
    admin_id = cq.from_user.id

    db = client.mongodb
    batch = await db.get_recent_batch(batch_id)
    current_link = batch.get("link", "")

    _edit_states[admin_id] = {
        "step": "awaiting_url",
        "batch_id": batch_id,
        "channel_id": int(channel_id)
    }

    await cq.message.edit_text(
        f"<blockquote>🔗 ʙᴜᴛᴛᴏɴ ᴜʀʟ ᴇᴅɪᴛ</blockquote>\n\n"
        f"Current: <code>{current_link}</code>\n\nNaya URL bhejo:"
    )
    await cq.answer()


@Client.on_callback_query(filters.regex(r"^pme_cancel#"))
async def on_edit_cancel(client: Client, cq: CallbackQuery):
    admin_id = cq.from_user.id
    _edit_states.pop(admin_id, None)
    await cq.message.edit_text("<blockquote>❌ ᴇᴅɪᴛ ᴄᴀɴᴄᴇʟʟᴇᴅ</blockquote>")
    await cq.answer()


@Client.on_message(filters.private & filters.text & ~filters.forwarded)
async def on_edit_text_input(client: Client, message: Message):
    """Edit flow ka text input — sirf tab chalega jab admin ka edit-state active ho."""
    admin_id = message.from_user.id
    state = _edit_states.get(admin_id)
    if not state:
        return  # Edit flow active nahi — kisi aur handler ke liye chhod do

    step = state["step"]
    batch_id = state["batch_id"]
    channel_id = state["channel_id"]
    db = client.mongodb

    if step == "awaiting_caption":
        new_meta = {}
        for line in message.text.strip().splitlines():
            if ":" in line:
                k, v = line.split(":", 1)
                k = k.strip().lower()
                if k in PLACEHOLDERS:
                    new_meta[k] = v.strip()
        if new_meta:
            await db.update_recent_batch(batch_id, new_meta)
        _edit_states.pop(admin_id, None)
        await _apply_channel_edit(client, message, batch_id, channel_id)

    elif step == "awaiting_url":
        new_url = message.text.strip()
        if not (new_url.startswith("http://") or new_url.startswith("https://") or new_url.startswith("t.me")):
            return await message.reply("⚠️ Valid URL bhejo (http:// ya https:// se start ho).")
        await db.update_recent_batch(batch_id, {"link": new_url})
        _edit_states.pop(admin_id, None)
        await _apply_channel_edit(client, message, batch_id, channel_id)


@Client.on_message(filters.private & filters.photo & ~filters.forwarded)
async def on_edit_photo_input(client: Client, message: Message):
    """Edit flow ka photo input — sirf tab chalega jab admin 'awaiting_banner' step pe ho."""
    admin_id = message.from_user.id
    state = _edit_states.get(admin_id)
    if not state or state.get("step") != "awaiting_banner":
        return

    batch_id = state["batch_id"]
    channel_id = state["channel_id"]
    db = client.mongodb

    batch = await db.get_recent_batch(batch_id)
    category = batch.get("category")
    if category:
        await db.set_post_template(category, banner_file_id=message.photo.file_id)

    _edit_states.pop(admin_id, None)
    await _apply_channel_edit(client, message, batch_id, channel_id, new_banner=message.photo.file_id)


async def _apply_channel_edit(client: Client, reply_to: Message, batch_id: str, channel_id: int, new_banner: str = None):
    """
    Core function — naya caption/banner/url format karke sirf
    USI channel ki post ko edit karta hai (Telegram edit_message_*).
    """
    db = client.mongodb
    batch = await db.get_recent_batch(batch_id)
    if not batch:
        return await reply_to.reply("<blockquote>✗ ʙᴀᴛᴄʜ ᴅᴀᴛᴀ ɴᴀʜɪ ᴍɪʟᴀ।</blockquote>")

    message_id = await db.get_posted_message_id(batch_id, channel_id)
    if not message_id:
        return await reply_to.reply("<blockquote>✗ ɪs ᴄʜᴀɴɴᴇʟ ᴋᴀ ᴍᴇssᴀɢᴇ ɪᴅ ɴᴀʜɪ ᴍɪʟᴀ।</blockquote>")

    category = batch.get("category")
    link = batch.get("link")

    template = await db.get_post_template(category) or {}
    banner_file_id = new_banner or template.get("banner_file_id") or ""
    caption_format = template.get("caption_format") or "{title}\n\n{synopsis}"
    caption = _format_caption(caption_format, batch, link)

    download_markup = InlineKeyboardMarkup([
        [InlineKeyboardButton("📥 ᴅᴏᴡɴʟᴏᴀᴅ", url=link)]
    ])

    try:
        if new_banner:
            # Banner badla hai — media edit karna padega
            await client.edit_message_media(
                chat_id=channel_id,
                message_id=message_id,
                media=InputMediaPhoto(media=new_banner, caption=caption),
                reply_markup=download_markup
            )
        elif banner_file_id:
            await client.edit_message_caption(
                chat_id=channel_id,
                message_id=message_id,
                caption=caption,
                reply_markup=download_markup
            )
        else:
            await client.edit_message_text(
                chat_id=channel_id,
                message_id=message_id,
                text=caption,
                reply_markup=download_markup
            )

        await reply_to.reply(
            f"<blockquote>✅ ᴘᴏsᴛ ᴇᴅɪᴛ ʜᴏ ɢᴀʏɪ!</blockquote>\n\n"
            f"📡 Channel: <code>{channel_id}</code>\n"
            f"Purani post delete nahi hui — wahi update ho gayi ✨"
        )
    except Exception as e:
        client.LOGGER(__name__, client.name).warning(f"[post_manager] Edit failed {channel_id}/{message_id}: {e}")
        await reply_to.reply(f"<blockquote>❌ ᴇᴅɪᴛ ꜰᴀɪʟ ʜᴏ ɢᴀʏᴀ:</blockquote>\n<code>{e}</code>")


# ═══════════════════════════════════════════════════════════
# PART 4 — MANAGE POSTS (category-wise browse list, bina channel jaaye)
# ═══════════════════════════════════════════════════════════
# Flow:
#   1. Admin "/manage_posts" bhejta hai (ya kahin se bhi button dabata hai)
#   2. Category list dikhti hai
#   3. Category select karne par, us category ke last 10 posted batches
#      ki list aati hai (Title — Date, Time format me)
#   4. "⬇️ Load More" se agle 10 aate hain
#   5. Kisi post pe click karne se — wo post kis-kis channel pe gayi thi,
#      uski list aati hai (kyunki edit channel-wise hota hai)
#   6. Channel select karne par — wahi purana edit menu khul jaata hai

PAGE_SIZE = 10


def _format_post_label(batch: dict) -> str:
    """Button label banata hai: Title — Date, Time (fallback agar title missing ho)"""
    title = batch.get("title", "").strip()
    category = batch.get("category", "")
    created_at = batch.get("created_at")

    if not title:
        title = f"Untitled ({category})"

    if created_at:
        date_str = created_at.strftime("%d %b, %I:%M %p")
    else:
        date_str = "N/A"

    label = f"{title} — {date_str}"
    if len(label) > 60:
        label = label[:57] + "..."
    return label


def _build_manage_category_buttons() -> InlineKeyboardMarkup:
    buttons = []
    row = []
    for key, label in CATEGORIES.items():
        row.append(InlineKeyboardButton(label, callback_data=f"pmm_cat#{key}#0"))
        if len(row) == 2:
            buttons.append(row)
            row = []
    if row:
        buttons.append(row)
    buttons.append([InlineKeyboardButton("‹ ʙᴀᴄᴋ", callback_data="pmm_to_pm_main")])
    return InlineKeyboardMarkup(buttons)


def _build_posts_list_buttons(category: str, batches: list, skip: int, total: int) -> InlineKeyboardMarkup:
    buttons = []
    for batch in batches:
        label = _format_post_label(batch)
        buttons.append([InlineKeyboardButton(
            f"📝 {label}",
            callback_data=f"pmm_view#{batch['batch_id']}"
        )])

    nav_row = []
    if skip + PAGE_SIZE < total:
        nav_row.append(InlineKeyboardButton(
            "⬇️ ʟᴏᴀᴅ ᴍᴏʀᴇ",
            callback_data=f"pmm_cat#{category}#{skip + PAGE_SIZE}"
        ))
    nav_row.append(InlineKeyboardButton("⬅️ ʙᴀᴄᴋ", callback_data="pmm_back_to_cat"))
    buttons.append(nav_row)

    return InlineKeyboardMarkup(buttons)


def _build_channel_list_for_post(batch_id: str, batch: dict) -> InlineKeyboardMarkup:
    """Ek specific post ki — kin channels pe gayi thi, unki list (edit ke liye select karna)"""
    posted = batch.get("posted_messages", {})
    buttons = []
    for channel_id_str in posted.keys():
        channel_id = int(channel_id_str)
        buttons.append([InlineKeyboardButton(
            f"📡 {channel_id}",
            callback_data=f"pmm_edit#{batch_id}#{channel_id}"
        )])
    if not buttons:
        buttons.append([InlineKeyboardButton("⚠️ ᴋᴏɪ ᴄʜᴀɴɴᴇʟ ʀᴇᴄᴏʀᴅ ɴᴀʜɪ", callback_data="pm_noop")])
    buttons.append([InlineKeyboardButton("⬅️ ʙᴀᴄᴋ", callback_data="pmm_back_to_cat")])
    return InlineKeyboardMarkup(buttons)


@Client.on_message(filters.command("manage_posts") & filters.private)
async def cmd_manage_posts(client: Client, message: Message):
    admins = getattr(client, "admins", [])
    if message.from_user.id not in admins:
        return await message.reply("<blockquote>✗ ᴛᴜ ᴀᴅᴍɪɴ ɴᴀʜɪ ʜᴀɪ ʙʜᴀɪ!</blockquote>")

    await message.reply(
        "<blockquote>📋 ᴍᴀɴᴀɢᴇ ᴘᴏsᴛs</blockquote>\n\nCategory select karo:",
        reply_markup=_build_manage_category_buttons()
    )


@Client.on_callback_query(filters.regex(r"^pmm_cat_menu$"))
async def on_manage_posts_button(client: Client, cq: CallbackQuery):
    """Post Manager settings menu se 'MANAGE POSTS' button dabane par ye trigger hoga."""
    admins = getattr(client, "admins", [])
    if cq.from_user.id not in admins:
        return await cq.answer("✗ ᴏɴʟʏ ᴀᴅᴍɪɴs!", show_alert=True)

    await cq.message.edit_text(
        "<blockquote>📋 ᴍᴀɴᴀɢᴇ ᴘᴏsᴛs</blockquote>\n\nCategory select karo:",
        reply_markup=_build_manage_category_buttons()
    )
    await cq.answer()


@Client.on_callback_query(filters.regex(r"^pmm_back_to_cat$"))
async def on_manage_back_to_cat(client: Client, cq: CallbackQuery):
    await cq.message.edit_text(
        "<blockquote>📋 ᴍᴀɴᴀɢᴇ ᴘᴏsᴛs</blockquote>\n\nCategory select karo:",
        reply_markup=_build_manage_category_buttons()
    )
    await cq.answer()


@Client.on_callback_query(filters.regex(r"^pmm_to_pm_main$"))
async def on_manage_back_to_pm_main(client: Client, cq: CallbackQuery):
    """MANAGE POSTS ke category-list page se seedha Post Manager settings (pm_main) pe wapas."""
    from plugins.post_manager_settings_part1 import pm_main
    await pm_main(client, cq)


@Client.on_callback_query(filters.regex(r"^pmm_cat#"))
async def on_manage_category_select(client: Client, cq: CallbackQuery):
    _, category, skip_str = cq.data.split("#")
    skip = int(skip_str)
    db = client.mongodb

    total = await db.count_posted_batches_by_category(category)
    if total == 0:
        return await cq.answer("⚠️ Is category me abhi tak koi post nahi hui!", show_alert=True)

    batches = await db.get_posted_batches_by_category(category, skip=skip, limit=PAGE_SIZE)
    label = CATEGORIES.get(category, category)

    text = f"<blockquote>📋 {label} — ᴘᴏsᴛs</blockquote>\n\nTotal: {total} | Dikha rahe: {skip + 1}-{skip + len(batches)}"
    markup = _build_posts_list_buttons(category, batches, skip, total)

    await cq.message.edit_text(text, reply_markup=markup)
    await cq.answer()


@Client.on_callback_query(filters.regex(r"^pmm_view#"))
async def on_manage_view_post(client: Client, cq: CallbackQuery):
    _, batch_id = cq.data.split("#")
    db = client.mongodb

    batch = await db.get_recent_batch(batch_id)
    if not batch:
        return await cq.answer("✗ Post data nahi mila!", show_alert=True)

    title = batch.get("title") or f"Untitled ({batch.get('category', '')})"

    await cq.message.edit_text(
        f"<blockquote>📝 {title}</blockquote>\n\n"
        f"Ye post kin channels pe gayi thi — edit karne ke liye channel select karo:",
        reply_markup=_build_channel_list_for_post(batch_id, batch)
    )
    await cq.answer()


@Client.on_callback_query(filters.regex(r"^pmm_edit#"))
async def on_manage_edit_select(client: Client, cq: CallbackQuery):
    """Channel select hote hi, wahi purana edit-menu khol do (Part 3 ka reuse)."""
    _, batch_id, channel_id = cq.data.split("#")
    db = client.mongodb

    batch = await db.get_recent_batch(batch_id)
    title = batch.get("title", "N/A")

    await cq.message.edit_text(
        f"<blockquote>✏️ ᴘᴏsᴛ ᴇᴅɪᴛ</blockquote>\n\n"
        f"📦 Title: <b>{title}</b>\n"
        f"📡 Channel: <code>{channel_id}</code>\n\n"
        f"Kya edit karna hai?",
        reply_markup=_build_edit_menu(batch_id, int(channel_id))
    )
    await cq.answer()