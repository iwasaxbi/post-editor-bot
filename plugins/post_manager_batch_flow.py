import re
from pyrogram import Client, filters
from pyrogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from pyrogram.errors.pyromod import ListenerTimeout

# ================================================================
# POST MANAGER — BATCH POSTING FLOW (the missing "pm_cat#" handler)
# Flow: category chosen -> channel checklist -> per-channel edit
# panel (caption/banner/buttons) -> confirmation -> post -> summary
# ================================================================

CATEGORIES = {
    "ANIME":    ("🎌", "ᴀɴɪᴍᴇ"),
    "MANHWA":   ("📖", "ᴍᴀɴʜᴡᴀ"),
    "H_MANHWA": ("🔞", "ʜ-ᴍᴀɴʜᴡᴀ"),
    "MOVIES":   ("🎬", "ᴍᴏᴠɪᴇs"),
    "TVSHOWS":  ("📺", "ᴛᴠ sʜᴏᴡs"),
    "TECH":     ("💻", "ᴛᴇᴄʜ"),
    "EDITING":  ("🎨", "ᴇᴅɪᴛɪɴɢ"),
    "CUSTOM":   ("✨", "ᴄᴜsᴛᴏᴍ"),
}


def _style(title: str, body_lines: list) -> str:
    text = f"<blockquote>❖ {title} ❞</blockquote>\n\n"
    text += "\n".join(body_lines)
    return text


async def _clear_listener(client: Client, user_id: int):
    """
    CRITICAL FIX: pyromod's client.listen() can leave a STALE listener
    registered for a user if a previous prompt (e.g. SET CAPTION) is
    still "waiting" when a new prompt (e.g. SET BUTTONS) also calls
    listen() for the same user_id. Both listeners then race for the
    next incoming text message — whichever grabs it first steals the
    input, causing caption text to land in buttons (or vice versa).
    Always call this right before client.listen() to guarantee only
    the newest prompt's listener is active.
    """
    try:
        client.stop_listening(user_id=user_id)
    except Exception:
        pass


def _parse_button_line(line: str):
    """
    User-friendly button-line parser. Accepts, in order of preference:
      1. "Text || Link"
      2. "Text | Link"
      3. "Text - Link"   (dash, spaced out, not part of a URL)
      4. "Text Link"     (just a space — last http(s) word in the line is the link,
                          everything before it is the button text)
    Returns {"text": ..., "url": ...} or None if no valid link found.
    """
    line = line.strip()
    if not line:
        return None

    url_match = re.search(r"(https?://\S+)", line)
    if not url_match:
        return None
    url = url_match.group(1).strip()

    # Everything except the URL itself becomes the candidate text
    text_part = (line[:url_match.start()] + line[url_match.end():]).strip()

    # Strip common separators left dangling at the edges: ||, |, -, :
    text_part = re.sub(r"^[\|\-:–—\s]+|[\|\-:–—\s]+$", "", text_part).strip()

    if not text_part:
        text_part = "🔗 ᴏᴘᴇɴ ʟɪɴᴋ"  # fallback label if user sent only a link

    return {"text": text_part, "url": url}


async def _get_batch_or_error(client: Client, query, batch_id: str):
    batch = await client.mongodb.get_recent_batch(batch_id)
    if not batch:
        await query.message.edit_text(
            _style("BATCH NOT FOUND", ["❖ THIS BATCH NO LONGER EXISTS OR WAS ALREADY POSTED."])
        )
        return None
    return batch


# ================================================================
# CATEGORY SELECTED (from channel_post.py's pm_cat# buttons)
# -> initializes per-channel templates + selection, shows checklist
# ================================================================
@Client.on_callback_query(filters.regex(r"^pm_cat#([\w-]+)#(\w+)$"))
async def pm_cat_selected(client: Client, query):
    if query.from_user.id not in client.admins:
        return await query.answer("✗ ᴏɴʟʏ ᴀᴅᴍɪɴs!", show_alert=True)
    await query.answer()

    m = re.match(r"^pm_cat#([\w-]+)#(\w+)$", query.data)
    batch_id, cat = m.group(1), m.group(2)

    if cat not in CATEGORIES:
        return await query.answer("✗ ɪɴᴠᴀʟɪᴅ ᴄᴀᴛᴇɢᴏʀʏ!", show_alert=True)

    batch = await _get_batch_or_error(client, query, batch_id)
    if not batch:
        return

    channels = await client.mongodb.get_category_channels(cat) or []
    if not channels:
        emoji, label = CATEGORIES[cat]
        return await query.message.edit_text(
            _style(f"{emoji} {label.upper()}", [
                "❖ NO CHANNELS LINKED TO THIS CATEGORY.",
                "❖ ADD CHANNELS FROM POST MANAGER SETTINGS FIRST.",
            ]),
            reply_markup=InlineKeyboardMarkup(
                [[InlineKeyboardButton("‹ ʙᴀᴄᴋ", callback_data=f"pm_cancel#{batch_id}")]]
            ),
        )

    # Category ka default template — per-channel template ka starting point
    tmpl = await client.mongodb.get_post_template(cat) or {}
    if batch.get("is_text_only") and batch.get("message_text"):
        default_caption = tmpl.get("caption_format") or batch.get("message_text")
    else:
        default_caption = tmpl.get("caption_format") or batch.get("link", "")
    default_banner = tmpl.get("banner_file_id") or ""

    channel_templates = batch.get("channel_templates") or {}
    channel_selection = batch.get("channel_selection") or {}
    for ch in channels:
        cid = str(ch["channel_id"])
        if cid not in channel_templates:
            channel_templates[cid] = {
                "caption": default_caption,
                "banner": default_banner,
                "buttons": [],
            }
        if cid not in channel_selection:
            channel_selection[cid] = True  # default: all selected

    await client.mongodb.update_recent_batch(batch_id, {
        "category": cat,
        "channel_templates": channel_templates,
        "channel_selection": channel_selection,
    })

    await _render_channel_list(client, query, batch_id, cat, channels, channel_selection)


async def _render_channel_list(client, query, batch_id, cat, channels, channel_selection):
    emoji, label = CATEGORIES[cat]
    rows = []
    for ch in channels:
        cid = str(ch["channel_id"])
        cname = ch.get("title") or cid
        mark = "✅" if channel_selection.get(cid, True) else "☐"
        rows.append([
            InlineKeyboardButton(f"{mark} {cname}", callback_data=f"pmb_toggle#{batch_id}#{cid}"),
            InlineKeyboardButton("✎ ᴇᴅɪᴛ", callback_data=f"pmb_editch#{batch_id}#{cid}"),
        ])

    selected_count = sum(1 for v in channel_selection.values() if v)
    rows.append([
        InlineKeyboardButton("☑ sᴇʟᴇᴄᴛ ᴀʟʟ", callback_data=f"pmb_selectall#{batch_id}"),
        InlineKeyboardButton("☐ ᴅᴇsᴇʟᴇᴄᴛ ᴀʟʟ", callback_data=f"pmb_deselectall#{batch_id}"),
    ])
    rows.append([InlineKeyboardButton("🚀 ᴘᴏsᴛ ɴᴏᴡ", callback_data=f"pmb_postnow#{batch_id}")])
    rows.append([
        InlineKeyboardButton("‹ ʙᴀᴄᴋ", callback_data=f"pm_cancel#{batch_id}"),
        InlineKeyboardButton("🏠 ʜᴏᴍᴇ", callback_data=f"pmb_home#{batch_id}"),
    ])

    text = _style(f"{emoji} {label.upper()} — sᴇʟᴇᴄᴛ ᴄʜᴀɴɴᴇʟs", [
        f"❖ {selected_count}/{len(channels)} CHANNELS SELECTED.",
        "❖ TAP NAME TO TOGGLE SELECTION.",
        "❖ TAP ✎ EDIT TO CHANGE CAPTION / BANNER / BUTTONS.",
    ])

    await query.message.edit_text(text, reply_markup=InlineKeyboardMarkup(rows))


# ================================================================
# TOGGLE SINGLE CHANNEL SELECTION
# ================================================================
@Client.on_callback_query(filters.regex(r"^pmb_toggle#([\w-]+)#(-?\d+)$"))
async def pmb_toggle(client: Client, query):
    if query.from_user.id not in client.admins:
        return await query.answer("✗ ᴏɴʟʏ ᴀᴅᴍɪɴs!", show_alert=True)

    m = re.match(r"^pmb_toggle#([\w-]+)#(-?\d+)$", query.data)
    batch_id, cid = m.group(1), m.group(2)

    batch = await _get_batch_or_error(client, query, batch_id)
    if not batch:
        return await query.answer()

    cat = batch.get("category")
    selection = batch.get("channel_selection") or {}
    selection[cid] = not selection.get(cid, True)
    await client.mongodb.update_recent_batch(batch_id, {"channel_selection": selection})
    await query.answer("✓ ᴜᴘᴅᴀᴛᴇᴅ")

    channels = await client.mongodb.get_category_channels(cat) or []
    await _render_channel_list(client, query, batch_id, cat, channels, selection)


@Client.on_callback_query(filters.regex(r"^pmb_(select|deselect)all#([\w-]+)$"))
async def pmb_select_all(client: Client, query):
    if query.from_user.id not in client.admins:
        return await query.answer("✗ ᴏɴʟʏ ᴀᴅᴍɪɴs!", show_alert=True)
    await query.answer()

    m = re.match(r"^pmb_(select|deselect)all#([\w-]+)$", query.data)
    mode, batch_id = m.group(1), m.group(2)

    batch = await _get_batch_or_error(client, query, batch_id)
    if not batch:
        return

    cat = batch.get("category")
    channels = await client.mongodb.get_category_channels(cat) or []
    selection = {str(ch["channel_id"]): (mode == "select") for ch in channels}
    await client.mongodb.update_recent_batch(batch_id, {"channel_selection": selection})

    await _render_channel_list(client, query, batch_id, cat, channels, selection)


# ================================================================
# EDIT SPECIFIC CHANNEL TEMPLATE (caption/banner/buttons — per channel)
# ================================================================
@Client.on_callback_query(filters.regex(r"^pmb_editch#([\w-]+)#(-?\d+)$"))
async def pmb_editch(client: Client, query):
    if query.from_user.id not in client.admins:
        return await query.answer("✗ ᴏɴʟʏ ᴀᴅᴍɪɴs!", show_alert=True)
    await query.answer()

    m = re.match(r"^pmb_editch#([\w-]+)#(-?\d+)$", query.data)
    batch_id, cid = m.group(1), m.group(2)

    batch = await _get_batch_or_error(client, query, batch_id)
    if not batch:
        return

    await _render_edit_panel(client, query, batch_id, cid, batch)


async def _render_edit_panel(client, query, batch_id, cid, batch):
    templates = batch.get("channel_templates") or {}
    tmpl = templates.get(cid, {"caption": "", "banner": "", "buttons": []})

    caption_preview = (tmpl.get("caption") or "")[:150] or "_ɴᴏᴛ sᴇᴛ_"
    has_banner = "✓ sᴇᴛ" if tmpl.get("banner") else "✗ ɴᴏᴛ sᴇᴛ"
    btns = tmpl.get("buttons") or []
    btn_status = ", ".join(b["text"] for b in btns) if btns else "ɴᴏɴᴇ"

    text = _style("EDIT CHANNEL TEMPLATE", [
        f"❖ BANNER: {has_banner}",
        f"❖ BUTTONS: {btn_status}",
        "❖ CAPTION:",
        f"<pre>{caption_preview}</pre>",
    ])

    rows = [
        [
            InlineKeyboardButton("✍️ ᴄᴀᴘᴛɪᴏɴ", callback_data=f"pmb_setcap#{batch_id}#{cid}"),
            InlineKeyboardButton("🖼 ʙᴀɴɴᴇʀ", callback_data=f"pmb_setban#{batch_id}#{cid}"),
        ],
        [
            InlineKeyboardButton("🔗 sᴇᴛ ʙᴛɴs", callback_data=f"pmb_setbtn#{batch_id}#{cid}"),
            InlineKeyboardButton("🗑 ʀᴍ ʙᴛɴs", callback_data=f"pmb_rmbtn#{batch_id}#{cid}"),
        ],
        [
            InlineKeyboardButton("‹ ʙᴀᴄᴋ", callback_data=f"pmb_backlist#{batch_id}"),
            InlineKeyboardButton("🏠 ʜᴏᴍᴇ", callback_data=f"pmb_home#{batch_id}"),
        ],
    ]

    await query.message.edit_text(text, reply_markup=InlineKeyboardMarkup(rows))


@Client.on_callback_query(filters.regex(r"^pmb_backlist#([\w-]+)$"))
async def pmb_backlist(client: Client, query):
    if query.from_user.id not in client.admins:
        return await query.answer("✗ ᴏɴʟʏ ᴀᴅᴍɪɴs!", show_alert=True)
    await query.answer()

    m = re.match(r"^pmb_backlist#([\w-]+)$", query.data)
    batch_id = m.group(1)

    batch = await _get_batch_or_error(client, query, batch_id)
    if not batch:
        return

    cat = batch.get("category")
    channels = await client.mongodb.get_category_channels(cat) or []
    selection = batch.get("channel_selection") or {}
    await _render_channel_list(client, query, batch_id, cat, channels, selection)


@Client.on_callback_query(filters.regex(r"^pmb_home#([\w-]+)$"))
async def pmb_home(client: Client, query):
    if query.from_user.id not in client.admins:
        return await query.answer("✗ ᴏɴʟʏ ᴀᴅᴍɪɴs!", show_alert=True)
    await query.answer()
    await query.message.edit_text(_style("HOME", ["❖ POSTING FLOW CLOSED."]))


# ================================================================
# SET CAPTION — PER CHANNEL
# ================================================================
@Client.on_callback_query(filters.regex(r"^pmb_setcap#([\w-]+)#(-?\d+)$"))
async def pmb_setcap(client: Client, query):
    if query.from_user.id not in client.admins:
        return await query.answer("✗ ᴏɴʟʏ ᴀᴅᴍɪɴs!", show_alert=True)
    await query.answer()

    m = re.match(r"^pmb_setcap#([\w-]+)#(-?\d+)$", query.data)
    batch_id, cid = m.group(1), m.group(2)

    await query.message.edit_text(
        _style("SET CAPTION", ["❖ SEND THE NEW CAPTION TEXT NOW (60s)."]),
        reply_markup=InlineKeyboardMarkup([
            [InlineKeyboardButton("✗ ᴄᴀɴᴄᴇʟ", callback_data=f"pmb_editch#{batch_id}#{cid}")],
            [
                InlineKeyboardButton("‹ ʙᴀᴄᴋ", callback_data=f"pmb_backlist#{batch_id}"),
                InlineKeyboardButton("🏠 ʜᴏᴍᴇ", callback_data=f"pmb_home#{batch_id}"),
            ],
        ]),
    )
    try:
        await _clear_listener(client, query.from_user.id)
        res = await client.listen(user_id=query.from_user.id, filters=filters.text, timeout=60)
        caption = res.text.strip()

        batch = await _get_batch_or_error(client, query, batch_id)
        if not batch:
            return
        templates = batch.get("channel_templates") or {}
        templates.setdefault(cid, {}).update({"caption": caption})
        await client.mongodb.update_recent_batch(batch_id, {"channel_templates": templates})
        batch["channel_templates"] = templates
        await _render_edit_panel(client, query, batch_id, cid, batch)

    except ListenerTimeout:
        await query.message.edit_text(
            _style("TIMEOUT", ["❖ TRY AGAIN."]),
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("‹ ʙᴀᴄᴋ", callback_data=f"pmb_editch#{batch_id}#{cid}")],
                [InlineKeyboardButton("🏠 ʜᴏᴍᴇ", callback_data=f"pmb_home#{batch_id}")],
            ]),
        )


# ================================================================
# SET BANNER — PER CHANNEL
# ================================================================
@Client.on_callback_query(filters.regex(r"^pmb_setban#([\w-]+)#(-?\d+)$"))
async def pmb_setban(client: Client, query):
    if query.from_user.id not in client.admins:
        return await query.answer("✗ ᴏɴʟʏ ᴀᴅᴍɪɴs!", show_alert=True)
    await query.answer()

    m = re.match(r"^pmb_setban#([\w-]+)#(-?\d+)$", query.data)
    batch_id, cid = m.group(1), m.group(2)

    await query.message.edit_text(
        _style("SET BANNER", ["❖ SEND THE NEW BANNER PHOTO NOW (60s)."]),
        reply_markup=InlineKeyboardMarkup([
            [InlineKeyboardButton("✗ ᴄᴀɴᴄᴇʟ", callback_data=f"pmb_editch#{batch_id}#{cid}")],
            [
                InlineKeyboardButton("‹ ʙᴀᴄᴋ", callback_data=f"pmb_backlist#{batch_id}"),
                InlineKeyboardButton("🏠 ʜᴏᴍᴇ", callback_data=f"pmb_home#{batch_id}"),
            ],
        ]),
    )
    try:
        await _clear_listener(client, query.from_user.id)
        res = await client.listen(user_id=query.from_user.id, filters=filters.photo, timeout=60)
        file_id = res.photo.file_id

        batch = await _get_batch_or_error(client, query, batch_id)
        if not batch:
            return
        templates = batch.get("channel_templates") or {}
        templates.setdefault(cid, {}).update({"banner": file_id})
        await client.mongodb.update_recent_batch(batch_id, {"channel_templates": templates})
        batch["channel_templates"] = templates
        await _render_edit_panel(client, query, batch_id, cid, batch)

    except ListenerTimeout:
        await query.message.edit_text(
            _style("TIMEOUT", ["❖ TRY AGAIN."]),
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("‹ ʙᴀᴄᴋ", callback_data=f"pmb_editch#{batch_id}#{cid}")],
                [InlineKeyboardButton("🏠 ʜᴏᴍᴇ", callback_data=f"pmb_home#{batch_id}")],
            ]),
        )


# ================================================================
# SET BUTTONS — PER CHANNEL
# ================================================================
@Client.on_callback_query(filters.regex(r"^pmb_setbtn#([\w-]+)#(-?\d+)$"))
async def pmb_setbtn(client: Client, query):
    if query.from_user.id not in client.admins:
        return await query.answer("✗ ᴏɴʟʏ ᴀᴅᴍɪɴs!", show_alert=True)
    await query.answer()

    m = re.match(r"^pmb_setbtn#([\w-]+)#(-?\d+)$", query.data)
    batch_id, cid = m.group(1), m.group(2)

    await query.message.edit_text(
        _style("SET BUTTONS", [
            "❖ SEND YOUR BUTTON(S) — ANY OF THESE WORK:",
            "<code>Click Here || https://t.me/link</code>",
            "<code>Click Here - https://t.me/link</code>",
            "<code>Click Here https://t.me/link</code>",
            "",
            "❖ ONE BUTTON PER LINE — MULTIPLE LINES = MULTIPLE BUTTONS.",
        ]),
        reply_markup=InlineKeyboardMarkup([
            [InlineKeyboardButton("✗ ᴄᴀɴᴄᴇʟ", callback_data=f"pmb_editch#{batch_id}#{cid}")],
            [
                InlineKeyboardButton("‹ ʙᴀᴄᴋ", callback_data=f"pmb_backlist#{batch_id}"),
                InlineKeyboardButton("🏠 ʜᴏᴍᴇ", callback_data=f"pmb_home#{batch_id}"),
            ],
        ]),
    )
    try:
        await _clear_listener(client, query.from_user.id)
        res = await client.listen(user_id=query.from_user.id, filters=filters.text, timeout=60)
        lines = [l for l in res.text.split("\n") if l.strip()]
        buttons = []
        for line in lines:
            btn = _parse_button_line(line)
            if btn:
                buttons.append(btn)

        if not buttons:
            return await query.message.edit_text(
                _style("INVALID FORMAT", [
                    "❖ COULDN'T FIND A VALID LINK IN YOUR MESSAGE.",
                    "❖ MAKE SURE THE LINE HAS A TEXT AND A http(s):// LINK.",
                    "❖ PREVIOUS BUTTONS UNTOUCHED.",
                ]),
                reply_markup=InlineKeyboardMarkup([
                    [InlineKeyboardButton("‹ ʙᴀᴄᴋ", callback_data=f"pmb_editch#{batch_id}#{cid}")],
                    [InlineKeyboardButton("🏠 ʜᴏᴍᴇ", callback_data=f"pmb_home#{batch_id}")],
                ]),
            )

        batch = await _get_batch_or_error(client, query, batch_id)
        if not batch:
            return
        templates = batch.get("channel_templates") or {}
        templates.setdefault(cid, {}).update({"buttons": buttons})
        await client.mongodb.update_recent_batch(batch_id, {"channel_templates": templates})
        batch["channel_templates"] = templates
        await _render_edit_panel(client, query, batch_id, cid, batch)

    except ListenerTimeout:
        await query.message.edit_text(
            _style("TIMEOUT", ["❖ TRY AGAIN."]),
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("‹ ʙᴀᴄᴋ", callback_data=f"pmb_editch#{batch_id}#{cid}")],
                [InlineKeyboardButton("🏠 ʜᴏᴍᴇ", callback_data=f"pmb_home#{batch_id}")],
            ]),
        )


@Client.on_callback_query(filters.regex(r"^pmb_rmbtn#([\w-]+)#(-?\d+)$"))
async def pmb_rmbtn(client: Client, query):
    if query.from_user.id not in client.admins:
        return await query.answer("✗ ᴏɴʟʏ ᴀᴅᴍɪɴs!", show_alert=True)
    await query.answer()

    m = re.match(r"^pmb_rmbtn#([\w-]+)#(-?\d+)$", query.data)
    batch_id, cid = m.group(1), m.group(2)

    batch = await _get_batch_or_error(client, query, batch_id)
    if not batch:
        return
    templates = batch.get("channel_templates") or {}
    templates.setdefault(cid, {}).update({"buttons": []})
    await client.mongodb.update_recent_batch(batch_id, {"channel_templates": templates})
    batch["channel_templates"] = templates
    await _render_edit_panel(client, query, batch_id, cid, batch)


# ================================================================
# POST NOW -> DOUBLE CONFIRMATION SCREEN
# ================================================================
@Client.on_callback_query(filters.regex(r"^pmb_postnow#([\w-]+)$"))
async def pmb_postnow(client: Client, query):
    if query.from_user.id not in client.admins:
        return await query.answer("✗ ᴏɴʟʏ ᴀᴅᴍɪɴs!", show_alert=True)
    await query.answer()

    m = re.match(r"^pmb_postnow#([\w-]+)$", query.data)
    batch_id = m.group(1)

    batch = await _get_batch_or_error(client, query, batch_id)
    if not batch:
        return

    cat = batch.get("category")
    selection = batch.get("channel_selection") or {}
    selected_ids = [cid for cid, v in selection.items() if v]

    if not selected_ids:
        return await query.answer("✗ ɴᴏ ᴄʜᴀɴɴᴇʟs sᴇʟᴇᴄᴛᴇᴅ!", show_alert=True)

    channels = await client.mongodb.get_category_channels(cat) or []
    names = [ch.get("title") or str(ch["channel_id"]) for ch in channels if str(ch["channel_id"]) in selected_ids]

    emoji, label = CATEGORIES.get(cat, ("📁", cat))
    text = _style("ARE YOU SURE, BOSS?", [
        f"❖ CATEGORY: {emoji} {label.upper()}",
        f"❖ CHANNELS: {', '.join(names)} ({len(names)} SELECTED)",
        "",
        "❖ ONCE POSTED — LIVE ON ALL SELECTED CHANNELS.",
        "❖ DOUBLE CHECK BEFORE YOU CONFIRM.",
    ])

    rows = [
        [
            InlineKeyboardButton("✅ ʏᴇs, ᴘᴏsᴛ", callback_data=f"pmb_confirm#{batch_id}"),
            InlineKeyboardButton("❌ ᴄᴀɴᴄᴇʟ", callback_data=f"pmb_backlist#{batch_id}"),
        ],
        [
            InlineKeyboardButton("‹ ʙᴀᴄᴋ", callback_data=f"pmb_backlist#{batch_id}"),
            InlineKeyboardButton("🏠 ʜᴏᴍᴇ", callback_data=f"pmb_home#{batch_id}"),
        ],
    ]
    await query.message.edit_text(text, reply_markup=InlineKeyboardMarkup(rows))


# ================================================================
# CONFIRM -> ACTUALLY POST TO SELECTED CHANNELS
# ================================================================
@Client.on_callback_query(filters.regex(r"^pmb_confirm#([\w-]+)$"))
async def pmb_confirm(client: Client, query):
    if query.from_user.id not in client.admins:
        return await query.answer("✗ ᴏɴʟʏ ᴀᴅᴍɪɴs!", show_alert=True)
    await query.answer("🚀 ᴘᴏsᴛɪɴɢ…")

    m = re.match(r"^pmb_confirm#([\w-]+)$", query.data)
    batch_id = m.group(1)

    batch = await _get_batch_or_error(client, query, batch_id)
    if not batch:
        return

    selection = batch.get("channel_selection") or {}
    templates = batch.get("channel_templates") or {}
    selected_ids = [cid for cid, v in selection.items() if v]

    success, failed = [], []
    posted_map = {}

    for cid in selected_ids:
        tmpl = templates.get(cid, {})
        caption = tmpl.get("caption", "")
        banner = tmpl.get("banner", "")
        btns = tmpl.get("buttons") or []
        markup = (
            InlineKeyboardMarkup([[InlineKeyboardButton(b["text"], url=b["url"])] for b in btns])
            if btns else None
        )

        try:
            channel_id = int(cid)
            if banner:
                sent = await client.send_photo(channel_id, photo=banner, caption=caption, reply_markup=markup)
            else:
                sent = await client.send_message(channel_id, text=caption, reply_markup=markup)
            posted_map[cid] = sent.id
            success.append(cid)
        except Exception as e:
            failed.append((cid, str(e)[:50]))

    if posted_map:
        await client.mongodb.save_posted_message_ids(batch_id, posted_map)
    await client.mongodb.update_recent_batch(batch_id, {"status": "posted"})

    lines = [f"❖ POSTED: {len(success)}/{len(selected_ids)} CHANNELS."]
    if failed:
        lines.append("❖ FAILED:")
        for cid, err in failed:
            lines.append(f"   • {cid} — {err}")

    text = _style("POST SUCCESSFUL" if not failed else "POST COMPLETED WITH ERRORS", lines)
    await query.message.edit_text(
        text,
        reply_markup=InlineKeyboardMarkup(
            [[InlineKeyboardButton("🏠 ʜᴏᴍᴇ", callback_data="pm_dummy_home")]]
        ),
    )


# ================================================================
# CANCEL WHOLE BATCH (pm_cancel# already sent by channel_post.py's
# category buttons — this handler was ALSO missing, adding it here)
# ================================================================
@Client.on_callback_query(filters.regex(r"^pm_cancel#([\w-]+)$"))
async def pm_cancel(client: Client, query):
    if query.from_user.id not in client.admins:
        return await query.answer("✗ ᴏɴʟʏ ᴀᴅᴍɪɴs!", show_alert=True)
    await query.answer()

    m = re.match(r"^pm_cancel#([\w-]+)$", query.data)
    batch_id = m.group(1)

    try:
        await client.mongodb.delete_recent_batch(batch_id)
    except Exception:
        pass

    await query.message.edit_text(
        _style("CANCELLED", ["❖ THIS BATCH WAS DISCARDED."]),
        reply_markup=InlineKeyboardMarkup([[
            InlineKeyboardButton("‹ ʙᴀᴄᴋ", callback_data="pm_dummy_home"),
            InlineKeyboardButton("🏠 ʜᴏᴍᴇ", callback_data="pm_dummy_home"),
        ]]),
    )


@Client.on_callback_query(filters.regex(r"^pm_dummy_home$"))
async def pm_dummy_home(client: Client, query):
    await query.answer("🏠 ᴄʟᴏsᴇᴅ", show_alert=False)