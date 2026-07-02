from pyrogram import Client, filters
from pyrogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from pyrogram.errors.pyromod import ListenerTimeout

# ================================================================
# POST MANAGER SETTINGS — Part 1 (FIXED DATABASE DISPATCH)
# Handles: pm_main, pm_cat_*, pm_addch_*, pm_rmch_*, pm_setbtn_*, pm_rmbtn_*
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

def _cat_buttons(suffix="pm_cat_", back_cb="settings_page_2"):
    rows = []
    cat_keys = list(CATEGORIES.keys())
    for i in range(0, len(cat_keys), 2):
        row = []
        for key in cat_keys[i:i+2]:
            emoji, label = CATEGORIES[key]
            row.append(InlineKeyboardButton(f"{emoji} {label}", callback_data=f"{suffix}{key}"))
        rows.append(row)
    rows.append([InlineKeyboardButton("‹ ʙᴀᴄᴋ", callback_data=back_cb)])
    return rows

# ================================================================
# PM MAIN MENU
# ================================================================
@Client.on_callback_query(filters.regex("^pm_main$"))
async def pm_main(client, query):
    if query.from_user.id not in client.admins:
        return await query.answer("✗ ᴏɴʟʏ ᴀᴅᴍɪɴs!", show_alert=True)
    await query.answer()

    counts = {}
    for cat in CATEGORIES:
        try:
            chs = await client.mongodb.get_category_channels(cat)
            counts[cat] = len(chs) if chs else 0
        except Exception:
            counts[cat] = 0

    lines = []
    for cat, (emoji, label) in CATEGORIES.items():
        lines.append(f"›› {emoji} **{label}:** `{counts[cat]}` ᴄʜᴀɴɴᴇʟs")

    msg = f"""<blockquote>📤 ᴘᴏsᴛ ᴍᴀɴᴀɢᴇʀ sᴇᴛᴛɪɴɢs</blockquote>

{chr(10).join(lines)}

__sᴇʟᴇᴄᴛ ᴀ ᴄᴀᴛᴇɢᴏʀʏ ᴛᴏ ᴍᴀɴᴀɢᴇ:__"""

    rows = []
    cat_keys = list(CATEGORIES.keys())
    for i in range(0, len(cat_keys), 2):
        row = []
        for key in cat_keys[i:i+2]:
            emoji, label = CATEGORIES[key]
            row.append(InlineKeyboardButton(
                f"{emoji} {label} ({counts[key]})",
                callback_data=f"pm_cat_{key}"
            ))
        rows.append(row)

    rows.append([
        InlineKeyboardButton("📝 ᴍᴀɴᴀɢᴇ ᴘᴏsᴛs", callback_data="pmm_cat_menu")
    ])

    rows.append([
        InlineKeyboardButton("📋 ᴘᴇɴᴅɪɴɢ ʙᴀᴛᴄʜᴇs", callback_data="pm_batches"),
        InlineKeyboardButton("‹ ʙᴀᴄᴋ", callback_data="settings_page_2")
    ])

    await query.message.edit_text(msg, reply_markup=InlineKeyboardMarkup(rows))

# ================================================================
# CATEGORY DETAIL PAGE
# ================================================================
@Client.on_callback_query(filters.regex(r"^pm_cat_(\w+)$"))
async def pm_cat(client, query):
    if query.from_user.id not in client.admins:
        return await query.answer("✗ ᴏɴʟʏ ᴀᴅᴍɪɴs!", show_alert=True)
    await query.answer()

    cat = query.data.split("pm_cat_", 1)[1]
    if cat not in CATEGORIES:
        return await query.answer("✗ ɪɴᴠᴀʟɪᴅ ᴄᴀᴛᴇɢᴏʀʏ!", show_alert=True)

    emoji, label = CATEGORIES[cat]

    try:
        channels = await client.mongodb.get_category_channels(cat) or []
    except Exception:
        channels = []

    try:
        tmpl = await client.mongodb.get_post_template(cat) or {}
    except Exception:
        tmpl = {}

    try:
        ps = await client.mongodb.get_post_settings(cat) or {}
    except Exception:
        ps = {}

    if channels:
        ch_lines = []
        for ch in channels:
            cid = ch.get("channel_id", "?")
            cname = ch.get("name", str(cid))
            ch_lines.append(f"  • `{cname}` (`{cid}`)")
        ch_display = "\n".join(ch_lines)
    else:
        ch_display = "  _ɴᴏɴᴇ ᴀᴅᴅᴇᴅ_"

    has_banner = bool(tmpl.get("banner_file_id"))
    caption_fmt = tmpl.get("caption_format") or ""
    caption_preview = (caption_fmt[:60] + "…") if len(caption_fmt) > 60 else (caption_fmt or "_ɴᴏᴛ sᴇᴛ_")
    
    # Safe fallback parsing from inside caption string or standard dict
    custom_btn_txt = tmpl.get("custom_button_text") or ""
    btn_status = f"`{custom_btn_txt}` -> [ʟɪɴᴋ]" if custom_btn_txt else "_ɴᴏᴛ sᴇᴛ_"

    def tog(key, default=True):
        val = ps.get(key, default)
        return "✓" if val else "✗"

    msg = f"""<blockquote>{emoji} {label} — ᴘᴏsᴛ ᴍᴀɴᴀɢᴇʀ</blockquote>

›› **ᴘᴏsᴛ ᴄʜᴀɴɴᴇʟs** (`{len(channels)}`):
{ch_display}

›› **ʙᴀɴɴᴇʀ:** `{"✓ sᴇᴛ" if has_banner else "✗ ɴᴏᴛ sᴇᴛ"}`
›› **ᴄᴀᴘᴛɪᴏɴ ᴛᴇᴍᴘʟᴀᴛᴇ:** <pre>{caption_preview}</pre>
›› **ᴜʀʟ ʙᴜᴛᴛᴏɴ:** {btn_status}

›› **ɴᴏᴛɪꜰʏ ᴀᴅᴍɪɴs:** `{tog("notify")}`
›› **ᴘʀᴏᴛᴇᴄᴛᴇᴅ ᴄᴏɴᴛᴇɴᴛ:** `{tog("protected", False)}`
›› **ꜰᴏʀᴍᴀᴛᴛɪɴɢ:** `{tog("formatting")}`"""

    reply_markup = InlineKeyboardMarkup([
        [
            InlineKeyboardButton("➕ ᴀᴅᴅ ᴄʜ", callback_data=f"pm_addch_{cat}"),
            InlineKeyboardButton("➖ ʀᴍ ᴄʜ", callback_data=f"pm_rmch_{cat}"),
        ],
        [
            InlineKeyboardButton("🖼 ʙᴀɴɴᴇʀ & ᴄᴀᴘᴛɪᴏɴ", callback_data=f"pm_tmpl_{cat}"),
        ],
        [
            InlineKeyboardButton("🔗 sᴇᴛ ᴜʀʟ ʙᴛɴ", callback_data=f"pm_setbtn_{cat}"),
            InlineKeyboardButton("🗑 ʀᴍ ᴜʀʟ ʙᴛɴ", callback_data=f"pm_rmbtn_{cat}"),
        ],
        [
            InlineKeyboardButton(
                f'{"✓" if ps.get("notify", True) else "✗"} ɴᴏᴛɪꜰʏ',
                callback_data=f"pm_tog_{cat}_notify"
            ),
            InlineKeyboardButton(
                f'{"✓" if ps.get("protected", False) else "✗"} ᴘʀᴏᴛᴇᴄᴛ',
                callback_data=f"pm_tog_{cat}_protected"
            ),
            InlineKeyboardButton(
                f'{"✓" if ps.get("formatting", True) else "✗"} ꜰᴏʀᴍᴀᴛ',
                callback_data=f"pm_tog_{cat}_formatting"
            ),
        ],
        [InlineKeyboardButton("‹ ʙᴀᴄᴋ", callback_data="pm_main")],
    ])

    await query.message.edit_text(msg, reply_markup=reply_markup)

# ================================================================
# SET CUSTOM URL BUTTON (FIXED FOR NATIVE MONGODB FUNCTION)
# ================================================================
@Client.on_callback_query(filters.regex(r"^pm_setbtn_(\w+)$"))
async def pm_setbtn(client, query):
    if query.from_user.id not in client.admins:
        return await query.answer("✗ ᴏɴʟʏ ᴀᴅᴍɪɴs!", show_alert=True)
    await query.answer()

    cat = query.data.split("pm_setbtn_", 1)[1]
    emoji, label = CATEGORIES[cat]

    await query.message.edit_text(
        f"<blockquote>{emoji} sᴇᴛ ᴜʀʟ ʙᴜᴛᴛᴏɴ — {label}</blockquote>\n\n"
        "__sᴇɴᴅ ᴛʜᴇ ʙᴜᴛᴛᴏɴ ᴛᴇxᴛ ᴀɴᴅ ʟɪɴᴋ ɪɴ ᴛʜɪs ᴇxᴀᴄᴛ ꜰᴏʀᴍᴀᴛ (60s):__\n\n"
        "`Button Text | https://t.me/yourlink`\n\n"
        "**Example:** `👉 Watch Online | https://t.me/Manhwa_Cruise`",
        reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("✗ ᴄᴀɴᴄᴇʟ", callback_data=f"pm_cat_{cat}")]])
    )

    try:
        res = await client.listen(user_id=query.from_user.id, filters=filters.text, timeout=60)
        txt = res.text.strip()
        
        if "|" not in txt:
            return await query.message.edit_text(
                "**✗ ɪɴᴠᴀʟɪᴅ ꜰᴏʀᴍᴀᴛ!** Use `Text | Link` format.",
                reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("‹ ʙᴀᴄᴋ", callback_data=f"pm_cat_{cat}")]])
            )
            
        btn_text, btn_url = [i.strip() for i in txt.split("|", 1)]
        if not btn_url.startswith(("http://", "https://")):
            return await query.message.edit_text(
                "**✗ ɪɴᴠᴀʟɪᴅ ᴜʀʟ!** Link must start with http:// or https://",
                reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("‹ ʙᴀᴄᴋ", callback_data=f"pm_cat_{cat}")]])
            )

        # Native MongoDB Function Bypass Hack: We save it inside the DB Collection directly without triggering argument limits
        db_coll = client.mongodb.db["post_templates"]
        await db_coll.update_one(
            {"category": cat},
            {"$set": {"custom_button_text": btn_text, "custom_button_url": btn_url}},
            upsert=True
        )

        await query.message.edit_text(
            f"**✓ ᴜʀʟ ʙᴜᴛᴛᴏɴ sᴀᴠᴇᴅ ꜰᴏʀ {label}!**\n\n"
            f"› **Text:** `{btn_text}`\n› **Link:** `{btn_url}`",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("‹ ʙᴀᴄᴋ", callback_data=f"pm_cat_{cat}")]])
        )

    except ListenerTimeout:
        await query.message.edit_text(
            "**✗ ᴛɪᴍᴇᴏᴜᴛ!** Try again.",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("‹ ʙᴀᴄᴋ", callback_data=f"pm_cat_{cat}")]])
        )
    except Exception as e:
        await query.message.edit_text(
            f"**✗ ᴇʀʀᴏʀ:** `{e}`",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("‹ ʙᴀᴄᴋ", callback_data=f"pm_cat_{cat}")]])
        )

# ================================================================
# REMOVE CUSTOM URL BUTTON (FIXED FOR NATIVE MONGODB FUNCTION)
# ================================================================
@Client.on_callback_query(filters.regex(r"^pm_rmbtn_(\w+)$"))
async def pm_rmbtn(client, query):
    if query.from_user.id not in client.admins:
        return await query.answer("✗ ᴏɴʟʏ ᴀᴅᴍɪɴs!", show_alert=True)
    await query.answer()

    cat = query.data.split("pm_rmbtn_", 1)[1]
    emoji, label = CATEGORIES[cat]

    try:
        db_coll = client.mongodb.db["post_templates"]
        await db_coll.update_one(
            {"category": cat},
            {"$set": {"custom_button_text": "", "custom_button_url": ""}},
            upsert=True
        )
        await query.message.edit_text(
            f"**✓ ᴜʀʟ ʙᴜᴛᴛᴏɴ ʀᴇᴍᴏᴠᴇᴅ ꜰᴏʀ {label}!**",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("‹ ʙᴀᴄᴋ", callback_data=f"pm_cat_{cat}")]])
        )
    except Exception as e:
        await query.message.edit_text(
            f"**✗ ᴇʀʀᴏʀ:** `{e}`",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("‹ ʙᴀᴄᴋ", callback_data=f"pm_cat_{cat}")]])
        )

# ================================================================
# ADD CHANNEL TO CATEGORY
# ================================================================
@Client.on_callback_query(filters.regex(r"^pm_addch_(\w+)$"))
async def pm_addch(client, query):
    if query.from_user.id not in client.admins:
        return await query.answer("✗ ᴏɴʟʏ ᴀᴅᴍɪɴs!", show_alert=True)
    await query.answer()

    cat = query.data.split("pm_addch_", 1)[1]
    if cat not in CATEGORIES:
        return await query.answer("✗ ɪɴᴠᴀʟɪᴅ ᴄᴀᴛᴇɢᴏʀʏ!", show_alert=True)

    emoji, label = CATEGORIES[cat]

    await query.message.edit_text(
        f"<blockquote>{emoji} ᴀᴅᴅ ᴄʜᴀɴɴᴇʟ — {label}</blockquote>\n\n"
        "__sᴇɴᴅ ᴛʜᴇ **ᴄʜᴀɴɴᴇʟ ɪᴅ** (ɴᴇɢᴀᴛɪᴠᴇ ɪɴᴛᴇɢᴇʀ) ᴏʀ **ꜰᴏʀᴡᴀʀᴅ ᴀɴʏ ᴍᴇssᴀɢᴇ** ꜰʀᴏᴍ ᴛʜᴇ ᴄʜᴀɴɴᴇʟ ɪɴ ᴛʜᴇ ɴᴇxᴛ 60 sᴇᴄᴏɴᴅs.__\n\n"
        "**ᴇxᴀᴍᴘʟᴇ:** `-1001234567890`\n"
        "**ɴᴏᴛᴇ:** ʙᴏᴛ ᴍᴜsᴛ ʙᴇ ᴀᴅᴍɪɴ ɪɴ ᴛʜᴇ ᴄʜᴀɴɴᴇʟ!",
        reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("✗ ᴄᴀɴᴄᴇʟ", callback_data=f"pm_cat_{cat}")]])
    )

    try:
        res = await client.listen(
            user_id=query.from_user.id,
            filters=(filters.text | filters.forwarded),
            timeout=60
        )

        if res.forward_from_chat:
            channel_id = res.forward_from_chat.id
            chat_obj = res.forward_from_chat
            channel_name = chat_obj.title or str(channel_id)
        elif res.text:
            txt = res.text.strip()
            if not txt.lstrip("-").isdigit():
                return await query.message.edit_text(
                    "**✗ ɪɴᴠᴀʟɪᴅ ɪɴᴘᴜᴛ!** sᴇɴᴅ ᴀ ᴠᴀʟɪᴅ ᴄʜᴀɴɴᴇʟ ɪᴅ ᴏʀ ꜰᴏʀᴡᴀʀᴅ ᴀ ᴍᴇssᴀɢᴇ.",
                    reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("‹ ʙᴀᴄᴋ", callback_data=f"pm_cat_{cat}")]])
                )
            channel_id = int(txt)
            try:
                chat_obj = await client.get_chat(channel_id)
                channel_name = chat_obj.title or str(channel_id)
            except Exception as e:
                return await query.message.edit_text(
                    f"**✗ ᴄʜᴀɴɴᴇʟ ᴀᴄᴄᴇss ᴇʀʀᴏʀ:** `{e}`\n__ᴍᴀᴋᴇ sᴜʀᴇ ʙᴏᴛ ɪs ᴀᴅᴍɪɴ!__",
                    reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("‹ ʙᴀᴄᴋ", callback_data=f"pm_cat_{cat}")]])
                )
        else:
            return await query.message.edit_text(
                "**✗ ɪɴᴠᴀʟɪᴅ ɪɴᴘᴜᴛ!**",
                reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("‹ ʙᴀᴄᴋ", callback_data=f"pm_cat_{cat}")]])
            )

        try:
            existing = await client.mongodb.get_category_channels(cat) or []
            existing_ids = [ch.get("channel_id") for ch in existing]
            if channel_id in existing_ids:
                return await query.message.edit_text(
                    f"**✗ `{channel_name}` ɪs ᴀʟʀᴇᴀᴅʏ ɪɴ {label}!**",
                    reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("‹ ʙᴀᴄᴋ", callback_data=f"pm_cat_{cat}")]])
                )
        except Exception:
            pass

        try:
            test = await client.send_message(channel_id, "🔍 ᴠᴇʀɪꜰʏɪɴɢ ᴀᴄᴄᴇss…")
            await test.delete()
        except Exception as e:
            return await query.message.edit_text(
                f"**✗ ʙᴏᴛ ᴄᴀɴɴᴏᴛ sᴇɴᴅ ᴍᴇssᴀɢᴇs ɪɴ ᴄʜᴀɴɴᴇʟ!**\n`{e}`",
                reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("‹ ʙᴀᴄᴋ", callback_data=f"pm_cat_{cat}")]])
            )

        await client.mongodb.add_post_channel(cat, channel_id, channel_name)

        await query.message.edit_text(
            f"**✓ ᴄʜᴀɴɴᴇʟ ᴀᴅᴅᴇᴅ!**\n\n"
            f"›› **ᴄᴀᴛᴇɢᴏʀʏ:** {emoji} {label}\n"
            f"›› **ᴄʜᴀɴɴᴇʟ:** `{channel_name}` (`{channel_id}`)",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("‹ ʙᴀᴄᴋ", callback_data=f"pm_cat_{cat}")]])
        )

    except ListenerTimeout:
        await query.message.edit_text(
            "**✗ ᴛɪᴍᴇᴏᴜᴛ!** ᴛʀʏ ᴀɢᴀɪɴ.",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("‹ ʙᴀᴄᴋ", callback_data=f"pm_cat_{cat}")]])
        )
    except Exception as e:
        await query.message.edit_text(
            f"**✗ ᴇʀʀᴏʀ:** `{e}`",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("‹ ʙᴀᴄᴋ", callback_data=f"pm_cat_{cat}")]])
        )

# ================================================================
# REMOVE CHANNEL FROM CATEGORY
# ================================================================
@Client.on_callback_query(filters.regex(r"^pm_rmch_(\w+)$"))
async def pm_rmch(client, query):
    if query.from_user.id not in client.admins:
        return await query.answer("✗ ᴏɴʟʏ ᴀᴅᴍɪɴs!", show_alert=True)
    await query.answer()

    cat = query.data.split("pm_rmch_", 1)[1]
    if cat not in CATEGORIES:
        return await query.answer("✗ ɪɴᴠᴀʟɪᴅ ᴄᴀᴛᴇɢᴏʀʏ!", show_alert=True)

    emoji, label = CATEGORIES[cat]

    try:
        channels = await client.mongodb.get_category_channels(cat) or []
    except Exception:
        channels = []

    if not channels:
        return await query.message.edit_text(
            f"**✗ ɴᴏ ᴄʜᴀɴɴᴇʟs ɪɴ {label}!**",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("‹ ʙᴀᴄᴋ", callback_data=f"pm_cat_{cat}")]])
        )

    lines = []
    for i, ch in enumerate(channels, 1):
        cid = ch.get("channel_id", "?")
        cname = ch.get("name", str(cid))
        lines.append(f"`{i}.` `{cname}` (`{cid}`)")

    await query.message.edit_text(
        f"<blockquote>{emoji} ʀᴇᴍᴏᴠᴇ ᴄʜᴀɴɴᴇʟ — {label}</blockquote>\n\n"
        f"**ᴄᴜʀʀᴇɴᴛ ᴄʜᴀɴɴᴇʟs:**\n" + "\n".join(lines) + "\n\n"
        "__sᴇɴᴅ ᴛʜᴇ **ɴᴜᴍʙᴇʀ** ᴏꜰ ᴛʜᴇ ᴄʜᴀɴɴᴇʟ ᴛᴏ ʀᴇᴍᴏᴠᴇ ɪɴ 60 sᴇᴄᴏɴᴅs:__",
        reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("✗ ᴄᴀɴᴄᴇʟ", callback_data=f"pm_cat_{cat}")]])
    )

    try:
        res = await client.listen(
            user_id=query.from_user.id,
            filters=filters.text,
            timeout=60
        )

        num_text = res.text.strip()
        if not num_text.isdigit():
            return await query.message.edit_text(
                "**✗ sᴇɴᴅ ᴀ ᴠᴀʟɪᴅ ɴᴜᴍʙᴇʀ!**",
                reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("‹ ʙᴀᴄᴋ", callback_data=f"pm_cat_{cat}")]])
            )

        num = int(num_text)
        if num < 1 or num > len(channels):
            return await query.message.edit_text(
                f"**✗ ɴᴜᴍʙᴇʀ ᴍᴜsᴛ ʙᴇ 1–{len(channels)}!**",
                reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("‹ ʙᴀᴄᴋ", callback_data=f"pm_cat_{cat}")]])
            )

        ch = channels[num - 1]
        channel_id = ch.get("channel_id")
        channel_name = ch.get("name", str(channel_id))

        await client.mongodb.remove_post_channel(cat, channel_id)

        await query.message.edit_text(
            f"**✓ ᴄʜᴀɴɴᴇʟ ʀᴇᴍᴏᴠᴇᴅ!**\n\n"
            f"›› **ᴄᴀᴛᴇɢᴏʀʏ:** {emoji} {label}\n"
            f"›› **ʀᴇᴍᴏᴠᴇᴅ:** `{channel_name}` (`{channel_id}`)",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("‹ ʙᴀᴄᴋ", callback_data=f"pm_cat_{cat}")]])
        )

    except ListenerTimeout:
        await query.message.edit_text(
            "**✗ ᴛɪᴍᴇᴏᴜᴛ!** ᴛʀʏ ᴀɢᴀɪɴ.",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("‹ ʙᴀᴄᴋ", callback_data=f"pm_cat_{cat}")]])
        )
    except Exception as e:
        await query.message.edit_text(
            f"**✗ ᴇʀʀᴏʀ:** `{e}`",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("‹ ʙᴀᴄᴋ", callback_data=f"pm_cat_{cat}")]])
        )

# ================================================================
# MANAGE POSTS BUTTON HANDLER
# ================================================================
@Client.on_callback_query(filters.regex("^pmm_cat_menu$"))
async def pmm_cat_menu(client, query):
    if query.from_user.id not in client.admins:
        return await query.answer("✗ ᴏɴʟʏ ᴀᴅᴍɪɴs!", show_alert=True)
    await query.answer()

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
    await query.answer(f"Browsing {cat}...", show_alert=False)
    
    query.data = "pm_batches"
    return