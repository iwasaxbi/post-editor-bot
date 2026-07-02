import re
import datetime
from pyrogram import Client, filters
from pyrogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from pyrogram.errors.pyromod import ListenerTimeout

# ================================================================
# POST MANAGER SETTINGS — Part 2
# Handles: pm_tmpl_*, pm_tog_*_*, pm_batches, pm_del_batch_*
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

CAPTION_HELP = """\
<blockquote>📝 ᴄᴀᴘᴛɪᴏɴ ᴘʟᴀᴄᴇʜᴏʟᴅᴇʀs</blockquote>

<pre>{title}      — ɴᴀᴍᴇ ᴏꜰ sᴇʀɪᴇs/ᴍᴏᴠɪᴇ
{status}     — ᴏɴɢᴏɪɴɢ / ᴄᴏᴍᴘʟᴇᴛᴇᴅ
{episodes}   — ᴇᴘɪsᴏᴅᴇ ɪɴꜰᴏ (ᴇ.ɢ. 1-12)
{quality}    — 480ᴘ / 720ᴘ / 1080ᴘ
{audio}      — ᴅᴜʙ / sᴜʙ
{genres}     — ᴀᴄᴛɪᴏɴ, ʀᴏᴍᴀɴᴄᴇ…
{synopsis}   — sʜᴏʀᴛ ᴅᴇsᴄʀɪᴘᴛɪᴏɴ
{link}       — ᴅᴏᴡɴʟᴏᴀᴅ ʙᴜᴛᴛᴏɴ ᴜʀʟ (ᴀᴜᴛᴏ)</pre>

__sᴇɴᴅ ʏᴏᴜʀ ᴄᴀᴘᴛɪᴏɴ ᴛᴇᴍᴘʟᴀᴛᴇ ɴᴏᴡ (60s):__"""

# ================================================================
# TEMPLATE — Banner + Caption set karo
# ================================================================
@Client.on_callback_query(filters.regex(r"^pm_tmpl_(\w+)$"))
async def pm_tmpl(client, query):
    if query.from_user.id not in client.admins:
        return await query.answer("✗ ᴏɴʟʏ ᴀᴅᴍɪɴs!", show_alert=True)
    await query.answer()

    cat = query.data.split("pm_tmpl_", 1)[1]
    if cat not in CATEGORIES:
        return await query.answer("✗ ɪɴᴠᴀʟɪᴅ ᴄᴀᴛᴇɢᴏʀʏ!", show_alert=True)

    emoji, label = CATEGORIES[cat]

    try:
        tmpl = await client.mongodb.get_post_template(cat) or {}
    except Exception:
        tmpl = {}

    has_banner = bool(tmpl.get("banner_file_id"))
    caption_fmt = tmpl.get("caption_format") or ""
    caption_preview = (caption_fmt[:80] + "…") if len(caption_fmt) > 80 else (caption_fmt or "_ɴᴏᴛ sᴇᴛ_")

    msg = f"""<blockquote>{emoji} ᴛᴇᴍᴘʟᴀᴛᴇ — {label}</blockquote>

›› **ʙᴀɴɴᴇʀ:** `{"✓ sᴇᴛ" if has_banner else "✗ ɴᴏᴛ sᴇᴛ"}`
›› **ᴄᴀᴘᴛɪᴏɴ:**
<pre>{caption_preview}</pre>

__sᴇʟᴇᴄᴛ ᴡʜᴀᴛ ʏᴏᴜ ᴡᴀɴᴛ ᴛᴏ ᴜᴘᴅᴀᴛᴇ:__"""

    reply_markup = InlineKeyboardMarkup([
        [
            InlineKeyboardButton("🖼 sᴇᴛ ʙᴀɴɴᴇʀ", callback_data=f"pm_setbanner_{cat}"),
            InlineKeyboardButton("🗑 ʀᴍ ʙᴀɴɴᴇʀ", callback_data=f"pm_rmbanner_{cat}"),
        ],
        [InlineKeyboardButton("📝 sᴇᴛ ᴄᴀᴘᴛɪᴏɴ", callback_data=f"pm_setcaption_{cat}")],
        [InlineKeyboardButton("‹ ʙᴀᴄᴋ", callback_data=f"pm_cat_{cat}")],
    ])

    await query.message.edit_text(msg, reply_markup=reply_markup)

# ================================================================
# SET BANNER
# ================================================================
@Client.on_callback_query(filters.regex(r"^pm_setbanner_(\w+)$"))
async def pm_setbanner(client, query):
    if query.from_user.id not in client.admins:
        return await query.answer("✗ ᴏɴʟʏ ᴀᴅᴍɪɴs!", show_alert=True)
    await query.answer()

    cat = query.data.split("pm_setbanner_", 1)[1]
    if cat not in CATEGORIES:
        return await query.answer("✗ ɪɴᴠᴀʟɪᴅ ᴄᴀᴛᴇɢᴏʀʏ!", show_alert=True)

    emoji, label = CATEGORIES[cat]

    await query.message.edit_text(
        f"<blockquote>{emoji} sᴇᴛ ʙᴀɴɴᴇʀ — {label}</blockquote>\n\n"
        "__sᴇɴᴅ ᴛʜᴇ **ʙᴀɴɴᴇʀ ᴘʜᴏᴛᴏ** ɪɴ ᴛʜᴇ ɴᴇxᴛ 60 sᴇᴄᴏɴᴅs:__",
        reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("✗ ᴄᴀɴᴄᴇʟ", callback_data=f"pm_tmpl_{cat}")]])
    )

    try:
        res = await client.listen(
            user_id=query.from_user.id,
            filters=filters.photo,
            timeout=60
        )

        file_id = res.photo.file_id

        try:
            tmpl = await client.mongodb.get_post_template(cat) or {}
        except Exception:
            tmpl = {}

        tmpl["banner_file_id"] = file_id
        await client.mongodb.set_post_template(
            cat,
            banner_file_id=file_id,
            caption_format=tmpl.get("caption_format", "")
        )

        await query.message.edit_text(
            f"**✓ ʙᴀɴɴᴇʀ sᴇᴛ ꜰᴏʀ {label}!**",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("‹ ʙᴀᴄᴋ", callback_data=f"pm_tmpl_{cat}")]])
        )

    except ListenerTimeout:
        await query.message.edit_text(
            "**✗ ᴛɪᴍᴇᴏᴜᴛ!** ᴛʀʏ ᴀɢᴀɪɴ.",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("‹ ʙᴀᴄᴋ", callback_data=f"pm_tmpl_{cat}")]])
        )
    except Exception as e:
        await query.message.edit_text(
            f"**✗ ᴇʀʀᴏʀ:** `{e}`",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("‹ ʙᴀᴄᴋ", callback_data=f"pm_tmpl_{cat}")]])
        )

# ================================================================
# REMOVE BANNER
# ================================================================
@Client.on_callback_query(filters.regex(r"^pm_rmbanner_(\w+)$"))
async def pm_rmbanner(client, query):
    if query.from_user.id not in client.admins:
        return await query.answer("✗ ᴏɴʟʏ ᴀᴅᴍɪɴs!", show_alert=True)
    await query.answer()

    cat = query.data.split("pm_rmbanner_", 1)[1]
    if cat not in CATEGORIES:
        return await query.answer("✗ ɪɴᴠᴀʟɪᴅ ᴄᴀᴛᴇɢᴏʀʏ!", show_alert=True)

    emoji, label = CATEGORIES[cat]

    try:
        tmpl = await client.mongodb.get_post_template(cat) or {}
        await client.mongodb.set_post_template(
            cat,
            banner_file_id="",
            caption_format=tmpl.get("caption_format", "")
        )
        await query.message.edit_text(
            f"**✓ ʙᴀɴɴᴇʀ ʀᴇᴍᴏᴠᴇᴅ ꜰᴏʀ {label}!**",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("‹ ʙᴀᴄᴋ", callback_data=f"pm_tmpl_{cat}")]])
        )
    except Exception as e:
        await query.message.edit_text(
            f"**✗ ᴇʀʀᴏʀ:** `{e}`",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("‹ ʙᴀᴄᴋ", callback_data=f"pm_tmpl_{cat}")]])
        )

# ================================================================
# SET CAPTION TEMPLATE
# ================================================================
@Client.on_callback_query(filters.regex(r"^pm_setcaption_(\w+)$"))
async def pm_setcaption(client, query):
    if query.from_user.id not in client.admins:
        return await query.answer("✗ ᴏɴʟʏ ᴀᴅᴍɪɴs!", show_alert=True)
    await query.answer()

    cat = query.data.split("pm_setcaption_", 1)[1]
    if cat not in CATEGORIES:
        return await query.answer("✗ ɪɴᴠᴀʟɪᴅ ᴄᴀᴛᴇɢᴏʀʏ!", show_alert=True)

    emoji, label = CATEGORIES[cat]

    await query.message.edit_text(
        f"<blockquote>{emoji} sᴇᴛ ᴄᴀᴘᴛɪᴏɴ — {label}</blockquote>\n\n"
        + CAPTION_HELP,
        reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("✗ ᴄᴀɴᴄᴇʟ", callback_data=f"pm_tmpl_{cat}")]])
    )

    try:
        res = await client.listen(
            user_id=query.from_user.id,
            filters=filters.text,
            timeout=60
        )

        caption = res.text.strip()
        if not caption:
            return await query.message.edit_text(
                "**✗ ᴇᴍᴘᴛʏ ᴄᴀᴘᴛɪᴏɴ!**",
                reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("‹ ʙᴀᴄᴋ", callback_data=f"pm_tmpl_{cat}")]])
            )

        try:
            tmpl = await client.mongodb.get_post_template(cat) or {}
        except Exception:
            tmpl = {}

        await client.mongodb.set_post_template(
            cat,
            banner_file_id=tmpl.get("banner_file_id", ""),
            caption_format=caption
        )

        preview = (caption[:100] + "…") if len(caption) > 100 else caption

        await query.message.edit_text(
            f"**✓ ᴄᴀᴘᴛɪᴏɴ sᴀᴠᴇᴅ ꜰᴏʀ {label}!**\n\n"
            f"<pre>{preview}</pre>",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("‹ ʙᴀᴄᴋ", callback_data=f"pm_tmpl_{cat}")]])
        )

    except ListenerTimeout:
        await query.message.edit_text(
            "**✗ ᴛɪᴍᴇᴏᴜᴛ!** ᴛʀʏ ᴀɢᴀɪɴ.",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("‹ ʙᴀᴄᴋ", callback_data=f"pm_tmpl_{cat}")]])
        )
    except Exception as e:
        await query.message.edit_text(
            f"**✗ ᴇʀʀᴏʀ:** `{e}`",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("‹ ʙᴀᴄᴋ", callback_data=f"pm_tmpl_{cat}")]])
        )

# ================================================================
# TOGGLE SETTINGS (notify / protected / formatting)
# ================================================================
@Client.on_callback_query(filters.regex(r"^pm_tog_(\w+)_(notify|protected|formatting)$"))
async def pm_toggle(client, query):
    if query.from_user.id not in client.admins:
        return await query.answer("✗ ᴏɴʟʏ ᴀᴅᴍɪɴs!", show_alert=True)

    parts = query.data.split("_")
    setting_key = parts[-1]                  
    cat = "_".join(parts[2:-1])             

    if cat not in CATEGORIES:
        return await query.answer("✗ ɪɴᴠᴀʟɪᴅ ᴄᴀᴛᴇɢᴏʀʏ!", show_alert=True)

    emoji, label = CATEGORIES[cat]

    try:
        ps = await client.mongodb.get_post_settings(cat) or {}
        defaults = {"notify": True, "protected": False, "formatting": True}
        current = ps.get(setting_key, defaults[setting_key])
        new_val = not current
        await client.mongodb.set_post_setting(cat, setting_key, new_val)
        await query.answer(
            f"{'✓' if new_val else '✗'} {setting_key} {'ᴏɴ' if new_val else 'ᴏꜰꜰ'} ꜰᴏʀ {label}",
            show_alert=False
        )
    except Exception as e:
        return await query.answer(f"✗ ᴇʀʀᴏʀ: {e}", show_alert=True)

    # Circular import error se bachne ke liye direct trigger callback data modify kiya
    query.data = f"pm_cat_{cat}"
    return 

# ================================================================
# PENDING BATCHES VIEW
# ================================================================
@Client.on_callback_query(filters.regex("^pm_batches$"))
async def pm_batches(client, query, filter_cat: str = None):
    if query.from_user.id not in client.admins:
        return await query.answer("✗ ᴏɴʟʏ ᴀᴅᴍɪɴs!", show_alert=True)
    await query.answer()

    try:
        batches = await client.mongodb.get_all_pending_batches() or []
    except Exception as e:
        return await query.message.edit_text(
            f"**✗ ᴇʀʀᴏʀ ꜰᴇᴛᴄʜɪɴɢ ʙᴀᴛᴄʜᴇs:** `{e}`",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("‹ ʙᴀᴄᴋ", callback_data="pm_main")]])
        )

    # CRITICAL FIX: jab category se navigate hua ho, sirf usi category ke batches rakho.
    # Pehle yeh filter missing tha isliye category select karne ka koi asar nahi padta tha —
    # hamesha saari categories mila ke ya khaali list dikh jaati thi.
    if filter_cat:
        batches = [b for b in batches if b.get("category") == filter_cat]

    back_cb = "pmm_cat_menu" if filter_cat else "pm_main"
    header_label = f" — {CATEGORIES.get(filter_cat, ('📁', filter_cat))[1]}" if filter_cat else ""

    if not batches:
        return await query.message.edit_text(
            f"<blockquote>📋 ᴘᴇɴᴅɪɴɢ ʙᴀᴛᴄʜᴇs{header_label}</blockquote>\n\n_ɴᴏ ᴘᴇɴᴅɪɴɢ ʙᴀᴛᴄʜᴇs ꜰᴏᴜɴᴅ!_",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("‹ ʙᴀᴄᴋ", callback_data=back_cb)]])
        )

    lines = []
    buttons = []

    for i, batch in enumerate(batches[:10], 1):   
        bid = batch.get("batch_id", "?")
        cat = batch.get("category", "?")
        file_count = batch.get("file_count", len(batch.get("messages", [])))
        ts = batch.get("timestamp", 0)
        status = batch.get("status", "pending")

        try:
            dt = datetime.datetime.utcfromtimestamp(ts)
            time_str = dt.strftime("%d %b, %H:%M UTC")
        except Exception:
            time_str = "?"

        cat_emoji = CATEGORIES.get(cat, ("📁", cat))[0]
        lines.append(
            f"`{i}.` {cat_emoji} **{cat}** — `{file_count}` ꜰɪʟᴇs | `{time_str}` | _{status}_"
        )

        buttons.append([
            InlineKeyboardButton(f"🗑 ᴅᴇʟ #{i} ({cat})", callback_data=f"pm_delbatch_{bid}")
        ])

    total = len(batches)
    msg = f"""<blockquote>📋 ᴘᴇɴᴅɪɴɢ ʙᴀᴛᴄʜᴇs{header_label}</blockquote>

›› **ᴛᴏᴛᴀʟ:** `{total}` ʙᴀᴛᴄʜ{"ᴇs" if total != 1 else ""}
{"_sʜᴏᴡɪɴɢ ꜰɪʀsᴛ 10:_" if total > 10 else ""}

""" + "\n".join(lines)

    buttons.append([
        InlineKeyboardButton("🗑 ᴄʟᴇᴀʀ ᴀʟʟ", callback_data="pm_clearbatches"),
        InlineKeyboardButton("‹ ʙᴀᴄᴋ", callback_data=back_cb)
    ])

    await query.message.edit_text(msg, reply_markup=InlineKeyboardMarkup(buttons))

# ================================================================
# DELETE SINGLE BATCH
# ================================================================
@Client.on_callback_query(filters.regex(r"^pm_delbatch_(.+)$"))
async def pm_delbatch(client, query):
    if query.from_user.id not in client.admins:
        return await query.answer("✗ ᴏɴʟʏ ᴀᴅᴍɪɴs!", show_alert=True)
    await query.answer()

    bid = query.data.split("pm_delbatch_", 1)[1]

    # Delete se pehle iss batch ki category note kar lo taaki delete ke baad
    # usi category ki filtered list dikhayi ja sake (context lost na ho)
    filter_cat = None
    try:
        batches = await client.mongodb.get_all_pending_batches() or []
        match = next((b for b in batches if b.get("batch_id") == bid), None)
        if match:
            filter_cat = match.get("category")
    except Exception:
        pass

    try:
        await client.mongodb.delete_recent_batch(bid)
        await query.answer("✓ ʙᴀᴛᴄʜ ᴅᴇʟᴇᴛᴇᴅ!", show_alert=False)
    except Exception as e:
        return await query.answer(f"✗ ᴇʀʀᴏʀ: {e}", show_alert=True)

    query.data = "pm_batches"
    await pm_batches(client, query, filter_cat=filter_cat)

# ================================================================
# CLEAR ALL BATCHES
# ================================================================
@Client.on_callback_query(filters.regex("^pm_clearbatches$"))
async def pm_clearbatches(client, query):
    if query.from_user.id not in client.admins:
        return await query.answer("✗ ᴏɴʟʏ ᴀᴅᴍɪɴs!", show_alert=True)
    await query.answer()

    try:
        await client.mongodb.clear_old_batches(max_age_hours=0)  
        await query.message.edit_text(
            "**✓ ᴀʟʟ ᴘᴇɴᴅɪɴɢ ʙᴀᴛᴄʜᴇs ᴄʟᴇᴀʀᴇᴅ!**",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("‹ ʙᴀᴄᴋ", callback_data="pm_main")]])
        )
    except Exception as e:
        await query.message.edit_text(
            f"**✗ ᴇʀʀᴏʀ:** `{e}`",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("‹ ʙᴀᴄᴋ", callback_data="pm_main")]])
        )

# ================================================================
# MANAGE POSTS BUTTON (pmm_cat_menu) HANDLER
# ================================================================
@Client.on_callback_query(filters.regex("^pmm_cat_menu$"))
async def pmm_cat_menu(client, query):
    if query.from_user.id not in client.admins:
        return await query.answer("✗ ᴏɴʟʏ ᴀᴅᴍɪɴs!", show_alert=True)
    await query.answer()

    lines = [
        "<blockquote>📝 ᴘᴏsᴛ ᴍᴀɴᴀɢᴇʀ — ʙʀᴏᴡsᴇ ᴘᴏsᴛs</blockquote>",
        "",
        "__sᴇʟᴇᴄᴛ ᴀ ᴄᴀᴛᴇɢᴏʀʏ ᴛᴏ ᴠɪᴇᴡ ᴀɴᴅ ᴍᴀɴᴀɢᴇ ʀᴇᴄᴇɴᴛ ʙᴀᴛᴄʜᴇs:__"
    ]

    rows = []
    cat_keys = list(CATEGORIES.keys())
    for i in range(0, len(cat_keys), 2):
        row = []
        for key in cat_keys[i:i+2]:
            emoji, label = CATEGORIES[key]
            row.append(InlineKeyboardButton(
                f"{emoji} {label}", 
                callback_data=f"pm_browse_cat_{key}" 
            ))
        rows.append(row)

    rows.append([InlineKeyboardButton("‹ ʙᴀᴄᴋ", callback_data="pm_main")])

    await query.message.edit_text(
        text="\n".join(lines),
        reply_markup=InlineKeyboardMarkup(rows)
    )

# ================================================================
# BROWSE CAT REDIRECT
# ================================================================
@Client.on_callback_query(filters.regex(r"^pm_browse_cat_(\w+)$"))
async def pm_browse_cat(client, query):
    if query.from_user.id not in client.admins:
        return await query.answer("✗ ᴏɴʟʏ ᴀᴅᴍɪɴs!", show_alert=True)

    cat = query.data.split("pm_browse_cat_", 1)[1]
    if cat not in CATEGORIES:
        return await query.answer("✗ ɪɴᴠᴀʟɪᴅ ᴄᴀᴛᴇɢᴏʀʏ!", show_alert=True)

    await query.answer()

    emoji, label = CATEGORIES[cat]

    try:
        channels = await client.mongodb.get_category_channels(cat) or []
    except Exception:
        channels = []

    if not channels:
        return await query.message.edit_text(
            f"<blockquote>{emoji} {label} — ᴄʜᴀɴɴᴇʟs</blockquote>\n\n"
            "_ɪs ᴄᴀᴛᴇɢᴏʀʏ ᴍᴇɪɴ ᴀʙʜɪ ᴋᴏɪ ᴄʜᴀɴɴᴇʟ ᴀᴅᴅ ɴᴀʜɪ ʜᴇ._\n"
            "__ᴘᴇʜʟᴇ ᴄᴀᴛᴇɢᴏʀʏ sᴇᴛᴛɪɴɢs sᴇ ᴄʜᴀɴɴᴇʟ ᴀᴅᴅ ᴋᴀʀᴏ.__",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("‹ ʙᴀᴄᴋ", callback_data="pmm_cat_menu")]])
        )

    rows = []
    for ch in channels:
        cid = ch.get("channel_id", "?")
        cname = ch.get("name") or ""
        # Agar DB mein naam save nahi hai ya sirf ID save hai, toh live fetch karo
        if not cname or cname == str(cid):
            try:
                chat_obj = await client.get_chat(cid)
                cname = chat_obj.title or str(cid)
            except Exception:
                cname = str(cid)
        rows.append([InlineKeyboardButton(f"📡 {cname}", callback_data=f"pm_pickch_{cat}_{cid}")])

    rows.append([InlineKeyboardButton("‹ ʙᴀᴄᴋ", callback_data="pmm_cat_menu")])

    await query.message.edit_text(
        f"<blockquote>{emoji} {label} — ᴄʜᴀɴɴᴇʟs</blockquote>\n\n"
        "__ᴇᴅɪᴛ ᴋᴀʀɴᴇ ᴋᴇ ʟɪʏᴇ ᴇᴋ ᴄʜᴀɴɴᴇʟ sᴇʟᴇᴄᴛ ᴋᴀʀᴏ:__",
        reply_markup=InlineKeyboardMarkup(rows)
    )

# ================================================================
# PICK CHANNEL — ab forward ka wait karo (detection file1's
# handle_direct_forward mein already hota hai, wahi edit panel
# banata hai — isliye yahan koi naya state banane ki zaroorat nahi)
# ================================================================
@Client.on_callback_query(filters.regex(r"^pm_pickch_(\w+)_(-?\d+)$"))
async def pm_pickch(client, query):
    if query.from_user.id not in client.admins:
        return await query.answer("✗ ᴏɴʟʏ ᴀᴅᴍɪɴs!", show_alert=True)
    await query.answer()

    # CRITICAL FIX: is pyrogram build mein CallbackQuery.match attribute exist nahi karta
    # (jaisa error tha: 'CallbackQuery' object has no attribute 'match').
    # Isliye query.data ko manually re.match se parse karo, baaki file ki tarah.
    m = re.match(r"^pm_pickch_(\w+)_(-?\d+)$", query.data)
    if not m:
        return await query.answer("✗ ɪɴᴠᴀʟɪᴅ ᴅᴀᴛᴀ!", show_alert=True)

    cat = m.group(1)
    channel_id = m.group(2)

    if cat not in CATEGORIES:
        return await query.answer("✗ ɪɴᴠᴀʟɪᴅ ᴄᴀᴛᴇɢᴏʀʏ!", show_alert=True)

    channel_name = None
    try:
        channels = await client.mongodb.get_category_channels(cat) or []
        match = next((c for c in channels if str(c.get("channel_id")) == channel_id), None)
        if match:
            channel_name = match.get("name")
    except Exception:
        pass

    # Yahan bhi ID kabhi na dikhe — agar DB mein naam nahi mila toh live fetch karo
    if not channel_name or channel_name == channel_id:
        try:
            chat_obj = await client.get_chat(int(channel_id))
            channel_name = chat_obj.title or channel_id
        except Exception:
            channel_name = channel_id

    await query.message.edit_text(
        f"<blockquote>📤 ᴇᴅɪᴛ ᴘᴏsᴛ — {channel_name}</blockquote>\n\n"
        "__ᴊɪs ᴍᴇssᴀɢᴇ ᴋᴏ ᴇᴅɪᴛ ᴋᴀʀɴᴀ ʜᴇ, ᴜsᴇ ʏᴀʜᴀɴ ꜰᴏʀᴡᴀʀᴅ ᴋᴀʀᴏ.__\n"
        "ʙᴏᴛ ᴀᴜᴛᴏᴍᴀᴛɪᴄ ᴅᴇᴛᴇᴄᴛ ᴋᴀʀᴋᴇ ᴛɪᴛʟᴇ, ʙᴀɴɴᴇʀ, ᴄᴀᴘᴛɪᴏɴ ᴀᴜʀ ᴜʀʟ ʙᴜᴛᴛᴏɴs ᴇᴅɪᴛ ᴋᴀʀɴᴇ ᴋᴇ ᴏᴘᴛɪᴏɴs ᴅᴇ ᴅᴇɢᴀ.",
        reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("‹ ʙᴀᴄᴋ", callback_data=f"pm_browse_cat_{cat}")]])
    )