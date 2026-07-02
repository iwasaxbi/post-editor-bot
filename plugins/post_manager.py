import asyncio
import uuid
from pyrogram import Client, filters
from pyrogram.types import Message, InlineKeyboardMarkup, InlineKeyboardButton, CallbackQuery, InputMediaPhoto, InputMediaVideo
from pyrogram.errors import FloodWait, MessageNotModified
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
            "title": first_message.caption[:30] if first_message.caption else "No Title"
        })
    await _notify_admins(client, batch_id, first_message, len(messages))

@Client.on_message(filters.channel)
async def detect_new_batch(client: Client, message: Message):
    monitored_channels = _get_monitored_channels(client)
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
    
    buttons = []
    custom_btn_added = False
    if db:
        try:
            db_coll = db.db["post_templates"]
            tmpl = await db_coll.find_one({"category": category})
            if tmpl:
                btn_text = tmpl.get("custom_button_text")
                btn_url = tmpl.get("custom_button_url")
                if btn_text and btn_url:
                    buttons.append([InlineKeyboardButton(btn_text, url=btn_url)])
                    custom_btn_added = True
        except Exception as e:
            client.LOGGER(__name__, client.name).warning(f"[post_manager] Custom button check error: {e}")

    if not custom_btn_added:
        buttons.append([InlineKeyboardButton("📥 ᴅᴏᴡɴʟᴏᴀᴅ", url=link)])

    download_markup = InlineKeyboardMarkup(buttons)

    posted_count = 0
    failed_channels = []
    channel_message_map = {}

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
            channel_message_map[str(ch_id)] = sent_msg.id
        except FloodWait as e:
            await asyncio.sleep(e.value if hasattr(e, "value") else e.x)
        except Exception as e:
            failed_channels.append(str(ch_id))
            client.LOGGER(__name__, client.name).warning(f"[post_manager] Post failed {ch_id}: {e}")

    await db.update_recent_batch(batch_id, {"status": "posted"})
    if channel_message_map:
        await db.save_posted_message_ids(batch_id, channel_message_map)

    result_text = f"<blockquote>✓ ᴘᴏsᴛᴇᴅ ᴛᴏ {posted_count}/{len(selected_channels)} ᴄʜᴀɴɴᴇʟs!</blockquote>"
    if failed_channels:
        result_text += f"\n\n⚠️ ꜰᴀɪʟᴇᴅ: {', '.join(failed_channels)}"
    
    try:
        if cq.message.caption is not None:
            await cq.message.edit_caption(result_text)
        else:
            await cq.message.edit_text(result_text)
    except Exception:
        pass

# ═══════════════════════════════════════════════════════════
# SAFE LIVE UPDATE HANDLERS (KEEPS VIEWS 100% INTACT)
# ═══════════════════════════════════════════════════════════

@Client.on_callback_query(filters.regex("^pmm_cat_menu$"))
async def pmm_cat_menu(client: Client, cq: CallbackQuery):
    await cq.answer()
    lines = [
        "<blockquote>📝 ᴘᴏsᴛ ᴍᴀɴᴀɢᴇʀ — ʙʀᴏᴡsᴇ ᴘᴏsᴛs</blockquote>",
        "",
        "__sᴇʟᴇᴄᴛ ᴀ ᴄᴀᴛᴇɢᴏʀʏ ᴛᴏ ʙʀᴏᴡsᴇ ʀᴇᴄᴇɴᴛ ʙᴀᴛᴄʜᴇs:__"
    ]

    rows = []
    cat_keys = list(CATEGORIES.keys())
    for i in range(0, len(cat_keys), 2):
        row = []
        for key in cat_keys[i:i+2]:
            label = CATEGORIES[key]
            row.append(InlineKeyboardButton(label, callback_data=f"pm_browse_cat_{key}"))
        rows.append(row)

    rows.append([InlineKeyboardButton("‹ ʙᴀᴄᴋ", callback_data="pm_main")])

    await cq.message.edit_text(
        text="\n".join(lines),
        reply_markup=InlineKeyboardMarkup(rows)
    )

@Client.on_callback_query(filters.regex(r"^pm_browse_cat_(\w+)$"))
async def pm_browse_cat(client: Client, cq: CallbackQuery):
    cat = cq.data.split("pm_browse_cat_", 1)[1]
    await cq.answer("⏳ Fetching from DB...")
    
    db = client.mongodb
    batches = []
    if db:
        try:
            cursor = db.db["recent_batches"].find({"category": cat, "status": "posted"}).sort("_id", -1).limit(10)
            batches = await cursor.to_list(length=10)
        except Exception as e:
            print(f"Error fetching batches: {e}")

    lines = [
        f"<blockquote>📂 ᴄᴀᴛᴇɢᴏʀʏ: {CATEGORIES.get(cat, cat)}</blockquote>",
        "",
        "__Recent 10 posted batches list:__" if batches else "⚠️ __Is category me koi posted batch nahi mila!__"
    ]

    buttons = []
    for b in batches:
        b_id = b.get("batch_id")
        title = b.get("title") or f"Batch #{b_id} ({b.get('file_count')} files)"
        buttons.append([InlineKeyboardButton(f"📦 {title[:35]}", callback_data=f"pm_view_p_#{b_id}")])

    buttons.append([InlineKeyboardButton("‹ ʙᴀᴄᴋ", callback_data="pmm_cat_menu")])

    await cq.message.edit_text(
        text="\n".join(lines),
        reply_markup=InlineKeyboardMarkup(buttons)
    )

@Client.on_callback_query(filters.regex(r"^pm_view_p_#(\w+)$"))
async def pm_view_posted_batch(client: Client, cq: CallbackQuery):
    batch_id = cq.data.split("pm_view_p_#")[1]
    await cq.answer()
    
    db = client.mongodb
    batch = await db.db["recent_batches"].find_one({"batch_id": batch_id})
    if not batch:
        return await cq.answer("✗ Batch data not found!", show_alert=True)

    lines = [
        "<blockquote>⚙️ ᴍᴀɴᴀɢᴇ ᴘᴏsᴛᴇᴅ ʙᴀᴛᴄʜ</blockquote>",
        "",
        f"🆔 **Batch ID:** `{batch_id}`",
        f"📂 **Category:** `{CATEGORIES.get(batch.get('category'), 'Unknown')}`",
        f"📦 **Total Files:** `{batch.get('file_count')}`",
        f"🔗 **Bot Link:** [Click Here]({batch.get('link')})",
        "",
        "🔒 __Safe Update: Click below to update Banner, Caption & Buttons WITHOUT losing your View Counts!__"
    ]

    buttons = [
        [InlineKeyboardButton("🔄 SAFE SYNC (KEEPS VIEWS INTACT)", callback_data=f"pm_full_sync_#{batch_id}")],
        [InlineKeyboardButton("‹ ʙᴀᴄᴋ", callback_data=f"pm_browse_cat_{batch.get('category')}")]
    ]

    await cq.message.edit_text(
        text="\n".join(lines),
        reply_markup=InlineKeyboardMarkup(buttons),
        disable_web_page_preview=True
    )

@Client.on_callback_query(filters.regex(r"^pm_full_sync_#(\w+)$"))
async def pm_full_sync_handler(client: Client, cq: CallbackQuery):
    batch_id = cq.data.split("pm_full_sync_#")[1]
    db = client.mongodb
    batch = await db.db["recent_batches"].find_one({"batch_id": batch_id})
    if not batch:
        return await cq.answer("✗ Batch not found!", show_alert=True)

    category = batch.get("category")
    posted_map = await db.db["posted_message_ids"].find_one({"batch_id": batch_id}) or {}
    msg_ids_map = posted_map.get("channel_message_map", {})

    if not msg_ids_map:
        return await cq.answer("⚠️ No active channel post records found!", show_alert=True)

    await cq.answer("🔄 Updating posts safely...", show_alert=False)

    # Fetch updated templates from database
    template = await db.get_post_template(category) or {}
    banner_file_id = template.get("banner_file_id") or ""
    caption_format = template.get("caption_format") or "{title}\n\n{synopsis}"
    caption = _format_caption(caption_format, batch, batch.get("link"))

    # Fetch updated button links
    buttons = []
    custom_btn_added = False
    try:
        tmpl = await db.db["post_templates"].find_one({"category": category})
        if tmpl:
            btn_text = tmpl.get("custom_button_text")
            btn_url = tmpl.get("custom_button_url")
            if btn_text and btn_url:
                buttons.append([InlineKeyboardButton(btn_text, url=btn_url)])
                custom_btn_added = True
    except Exception:
        pass

    if not custom_btn_added:
        buttons.append([InlineKeyboardButton("📥 ᴅᴏᴡɴʟᴏᴀᴅ", url=batch.get("link"))])

    new_markup = InlineKeyboardMarkup(buttons)
    success_count = 0

    for ch_id_str, msg_id in list(msg_ids_map.items()):
        ch_id = int(ch_id_str)
        try:
            if banner_file_id:
                # 🛠️ ULTIMATE JUGAD: Direct media edit text + photo change safely (Keeps views intact!)
                await client.edit_message_media(
                    chat_id=ch_id,
                    message_id=int(msg_id),
                    media=InputMediaPhoto(media=banner_file_id, caption=caption),
                    reply_markup=new_markup
                )
                success_count += 1
            else:
                # Agar post sirf text message thi
                try:
                    await client.edit_message_text(
                        chat_id=ch_id,
                        message_id=int(msg_id),
                        text=caption,
                        reply_markup=new_markup
                    )
                except MessageNotModified:
                    await client.edit_message_reply_markup(
                        chat_id=ch_id,
                        message_id=int(msg_id),
                        reply_markup=new_markup
                    )
                success_count += 1
        except Exception as e:
            print(f"Error syncing to channel {ch_id_str}: {e}")

    await cq.answer(f"🚀 Safe Sync Complete! {success_count} posts updated (Views Safe).", show_alert=True)