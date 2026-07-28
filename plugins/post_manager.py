import asyncio
import re
import uuid
from datetime import datetime
from pyrogram import Client, filters
from pyrogram.types import Message, InlineKeyboardMarkup, InlineKeyboardButton, CallbackQuery, InputMediaPhoto
from pyrogram.errors import FloodWait, MessageNotModified
from pyrogram.enums import ChatType
from helper.helper_func import encode

# Global state tracker for input modes
_edit_states = {}

# ═══════════════════════════════════════════════════════════
# PART 1 — HELPER FUNCTIONS & CORE LOGIC
# ═══════════════════════════════════════════════════════════

def _get_monitored_channels(client: Client) -> set:
    monitored = set()
    primary = getattr(client, "db", None)
    if primary:
        try: monitored.add(int(primary))
        except: pass

    primary2 = getattr(client, "primary_db_channel", None)
    if primary2:
        try: monitored.add(int(primary2))
        except: pass

    db_channels = getattr(client, "db_channels", {}) or {}
    for channel_id_str, channel_data in db_channels.items():
        if channel_data.get("is_active", True):
            try: monitored.add(int(channel_id_str))
            except: continue
    return monitored

async def _generate_batch_link(client: Client, channel_id: int, message_id: int) -> str:
    converted_msg = message_id * abs(channel_id)
    string = f"get-{converted_msg}"
    base64_string = await encode(string)
    return f"https://t.me/{client.username}?start={base64_string}"

def _build_panel_text(b: dict) -> str:
    caption_snippet = b.get('custom_caption', 'ɴᴏ ᴄᴀᴘᴛɪᴏɴ')
    if len(caption_snippet) > 300:
        caption_snippet = caption_snippet[:300] + "..."

    custom_btns = b.get("custom_buttons") or []
    if custom_btns:
        btn_status = ", ".join(btn.get("text", "?") for btn in custom_btns)
    else:
        btn_status = "ɴᴏɴᴇ sᴇᴛ (ɴᴏ ʙᴜᴛᴛᴏɴ ᴡɪʟʟ ʙᴇ sʜᴏᴡɴ)"

    return (
        "<blockquote>⚙️ ᴍᴀɴᴀɢᴇ ᴘᴏsᴛᴇᴅ ᴍᴇssᴀɢᴇ</blockquote>\n\n"
        f"📝 **ᴛɪᴛʟᴇ:** `{b.get('title', 'None')}`\n"
        f"🕒 **ᴘᴏsᴛ ᴛɪᴍɪɴɢ:** `{b.get('post_time', 'Unknown')}`\n"
        f"🆔 **ᴍᴇssᴀɢᴇ ɪᴅ:** `{b.get('msg_id', 'None')}`\n"
        f"🔗 **ᴜʀʟ ʙᴜᴛᴛᴏɴ(s):** `{btn_status}`\n\n"
        f"💬 **ᴄᴀᴘᴛɪᴏɴ ᴘʀᴇᴠɪᴇᴡ:**\n`{caption_snippet}`\n\n"
        "__⚙️ ᴇᴅɪᴛ ᴘᴀʀᴀᴍᴇᴛᴇʀs ʙᴇʟᴏᴡ ᴛᴏ sʏɴᴄ ᴄʜᴀɴɴᴇʟ ᴘᴏsᴛ ʟɪᴠᴇ__"
    )

def _build_panel_markup(msg_id: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("📝 ᴇᴅɪᴛ ᴛɪᴛʟᴇ", callback_data=f"inst_title_{msg_id}"),
         InlineKeyboardButton("🖼️ ᴇᴅɪᴛ ʙᴀɴɴᴇʀ", callback_data=f"inst_banner_{msg_id}")],
        [InlineKeyboardButton("✍️ ᴇᴅɪᴛ ᴄᴀᴘᴛɪᴏɴ", callback_data=f"inst_caption_{msg_id}"),
         InlineKeyboardButton("🔗 ᴇᴅɪᴛ ᴜʀʟ ʙᴛɴs", callback_data=f"inst_button_{msg_id}")],
        [InlineKeyboardButton("🔄 ᴀᴘᴘʟʏ sᴀꜰᴇ sʏɴᴄ ɴᴏᴡ", callback_data=f"inst_sync_{msg_id}")],
        [InlineKeyboardButton("🎯 ᴄʜᴀɴɢᴇ ᴛᴀʀɢᴇᴛ", callback_data=f"inst_target_{msg_id}")],
        [InlineKeyboardButton("‹ ʙᴀᴄᴋ", callback_data="inst_home"),
         InlineKeyboardButton("🏠 ʜᴏᴍᴇ", callback_data="inst_home")]
    ])

# ═══════════════════════════════════════════════════════════
# TARGET-CHANGE HELPER — "Change Target" ke liye reusable parser.
# Ye handle_direct_forward wali t.me-link parsing logic (line ~135) jaisi
# hi hai, bas yahan sirf ek text input se chat_id + msg_id nikalta hai
# (t.me link YA raw channel ID + message id "channel_id msg_id" format me).
# ═══════════════════════════════════════════════════════════
# ═══════════════════════════════════════════════════════════
# TARGET-CHANGE HELPER — "Change Target" ke liye reusable parser.
# Ye handle_direct_forward wali t.me-link parsing logic (line ~135) jaisi
# hi hai, bas yahan sirf ek text input se chat_id + msg_id nikalta hai
# (t.me link YA raw channel ID + message id "channel_id msg_id" format me).
#
# FIX: pehle username-based t.me link (t.me/channelname/123) reject ho
# jaata tha kyunki us se numeric chat_id nikalne ke liye extra API call
# chahiye thi jo add nahi ki gayi thi. Ab client.get_chat(username) call
# karke uska numeric ID resolve karte hain — bot us channel me admin/member
# hona chahiye, warna Telegram khud error dega jo hum wapas None, None
# ke roop me handle karte hain (reason ke saath log karke).
#
# FIX 2: agar sirf channel_id diya gaya (message_id nahi), pehle ye bhi
# generic "invalid format" maan liya jaata tha. Ab is case ko alag se
# pehchan ke specific error return karte hain ("msg_id_missing") taaki
# caller clear message dikha sake — koi guesswork/auto-pick nahi karte,
# dono values hamesha explicitly chahiye.
# ═══════════════════════════════════════════════════════════
async def _parse_target_input(client: Client, text: str, log=None):
    """
    Returns (chat_id, msg_id, error) tuple.
    On success: (chat_id, msg_id, None)
    On failure: (None, None, error_code) where error_code is one of:
      "msg_id_missing" -> only a channel_id/username was given, no message id
      "invalid"        -> couldn't parse or resolve at all
    Accepts:
      - t.me link with numeric channel: https://t.me/c/1234567890/123
      - t.me link with username:        https://t.me/channelname/123
      - raw form: "-1001234567890 123"  (channel_id space msg_id)
      - raw form: "channelname 123"     (username space msg_id)
    """
    text = text.strip()

    if "t.me/" in text:
        parts = text.split("/")
        if len(parts) >= 5:
            try:
                chat_id_part = parts[-2]
                msg_id = int(parts[-1].split("?")[0])
            except Exception:
                return None, None, "invalid"

            if chat_id_part.isdigit():
                return int(f"-100{chat_id_part}"), msg_id, None

            # username-based t.me link — resolve via get_chat
            resolved = await _resolve_username_to_chat_id(client, chat_id_part, log)
            if resolved is None:
                return None, None, "invalid"
            return resolved, msg_id, None

        # t.me link without a message id segment (e.g. just t.me/channelname)
        return None, None, "msg_id_missing"

    # raw "identifier msg_id" format
    tokens = text.split()
    if len(tokens) == 2:
        chat_id_str, msg_id_str = tokens
        try:
            msg_id = int(msg_id_str)
        except ValueError:
            return None, None, "invalid"

        if chat_id_str.lstrip("-").isdigit():
            return int(chat_id_str), msg_id, None

        # bare username given instead of numeric id
        resolved = await _resolve_username_to_chat_id(client, chat_id_str, log)
        if resolved is None:
            return None, None, "invalid"
        return resolved, msg_id, None

    if len(tokens) == 1:
        # only one token given — could be a channel_id or username but no msg_id
        return None, None, "msg_id_missing"

    return None, None, "invalid"

async def _resolve_username_to_chat_id(client: Client, username: str, log=None):
    """Resolves a public channel username to its numeric chat_id via get_chat.
    Returns None if resolution fails for any reason (bot not a member, invalid
    username, etc.) — caller treats this as an 'invalid' target."""
    username = username.lstrip("@")
    try:
        chat = await client.get_chat(username)
        return chat.id
    except Exception as e:
        if log:
            log.info(f"[post_manager] _resolve_username_to_chat_id: get_chat('{username}') failed: {e}")
        return None


async def _safe_get_db(client: Client):
    """Safely extracts the active MongoDB instance dynamically"""
    for attr in ["mongodb", "db", "mongo", "database"]:
        db_obj = getattr(client, attr, None)
        if db_obj:
            return db_obj
    return None

# ═══════════════════════════════════════════════════════════
# STATE EXPIRY HELPER — 5 minute se purana edit-state ab
# automatically invalid/stuck nahi manega, khud clear ho jayega.
# Isse manual /resetstate command ki zarurat nahi padegi.
# ═══════════════════════════════════════════════════════════
STATE_EXPIRY_SECONDS = 300  # 5 minutes

def _get_valid_state(user_id: int):
    """_edit_states se state nikalta hai, agar expired hai to khud hata deta hai aur None return karta hai."""
    state = _edit_states.get(user_id)
    if not state:
        return None
    ts = state.get("ts")
    if ts and (datetime.now() - ts).total_seconds() > STATE_EXPIRY_SECONDS:
        _edit_states.pop(user_id, None)
        return None
    return state

# ═══════════════════════════════════════════════════════════
# PART 2 — MESSAGE INCOMING & FORWARD ROUTER
# ═══════════════════════════════════════════════════════════

# CRITICAL FIX: pehle yahan Python ka "or" tha (filters.forwarded or filters.incoming)
# jo galat tha — Python ka "or" filter objects pe short-circuit ho jaata hai aur
# sirf filters.forwarded hi effectively use hota tha, filters.incoming silently
# ignore ho jaata tha. Pyrogram mein filters combine karne ke liye "|" operator
# chahiye, Python ka "or" nahi.
@Client.on_message(filters.private & (filters.forwarded | filters.incoming), group=-100)
async def handle_direct_forward(client: Client, message: Message):
    log = client.LOGGER(__name__, client.name)
    admins = getattr(client, "admins", [])

    # DEBUG LOG: pehle yahan print() tha jiska output is container mein
    # kabhi dikhta hi nahi tha (buffered/invisible) — ab client.LOGGER use
    # kar rahe hain jo guaranteed dikhta hai.
    log.info(f"[post_manager] message received from user_id={message.from_user.id} | admins={admins}")

    if message.from_user.id not in admins:
        log.info(f"[post_manager] IGNORED — user_id={message.from_user.id} is NOT in admins list")
        return

    # FIX: command check ab sabse pehle hota hai — pehle ye check link-parsing ke
    # BAAD tha, isliye agar koi command (jaise /pbroadcast) ke text me t.me/ link
    # bhi tha (jaise ek broadcast button ka URL), toh chat_id/msg_id mil jaate the
    # aur "is a command, ignore" wala check silently skip ho jaata tha — is wajah
    # se /pbroadcast jaisa command yahin "consume" ho jaata tha aur broadcast
    # plugin tak pahuchta hi nahi tha. Ab / se shuru hone wala koi bhi message,
    # chahe usme link ho ya na ho, hamesha yahin turant ignore ho jayega.
    if message.text and message.text.startswith("/"):
        log.info("[post_manager] Message is a command, ignoring (not a forward/link).")
        return

    chat_id, msg_id = None, None

    # CRITICAL FIX: message.forward_from_chat.type Pyrogram ke naye version mein
    # ek STRING "channel" nahi hota — ye ek ENUM hota hai (ChatType.CHANNEL).
    # Pehle yahan `== "channel"` (string) compare ho raha tha jo hamesha False
    # aata tha (enum kabhi bhi plain string ke barabar nahi hota), isliye
    # chat_id/msg_id hamesha None reh jaate the aur poora forward silently
    # "not a forward/link" maan liya jaata tha — YAHI ASLI BUG THA.
    if message.forward_from_chat and message.forward_from_chat.type == ChatType.CHANNEL:
        chat_id = message.forward_from_chat.id
        msg_id = message.forward_from_message_id
    elif message.text and ("t.me/" in message.text):
        parts = message.text.split("/")
        if len(parts) >= 5:
            try:
                chat_id_part = parts[-2]
                msg_id = int(parts[-1].split("?")[0])
                if chat_id_part.isdigit():
                    chat_id = int(f"-100{chat_id_part}")
                else:
                    # FIX: pehle yahan agar link username-based tha (t.me/channelname/123),
                    # chat_id ek STRING (jaise "avihun") reh jaata tha — resolve nahi hota
                    # tha. Baad me jab _generate_batch_link me abs(channel_id) chalta tha,
                    # to "TypeError: bad operand type for abs(): 'str'" crash hota tha.
                    # Ab yahan bhi wahi _resolve_username_to_chat_id helper use karte hain
                    # jo "Change Target" flow me use hota hai, taaki username link yahan
                    # bhi turant numeric chat_id me convert ho jaye.
                    chat_id = await _resolve_username_to_chat_id(client, chat_id_part, log)
            except Exception as e:
                log.info(f"[post_manager] Failed to parse t.me link: {e}")

    log.info(f"[post_manager] extracted chat_id={chat_id} msg_id={msg_id} forward_from_chat={message.forward_from_chat}")

    if not chat_id or not msg_id:
        if message.text and message.text.startswith("/"):
            log.info("[post_manager] Message is a command, ignoring (not a forward/link).")
            return

        # CRITICAL FIX: purana .get() ki jagah ab _get_valid_state() use karte hain
        # jo automatically 5-min se purana/stuck state clear kar deta hai — isse
        # link generator kabhi permanently "stuck" nahi hoga.
        state = _get_valid_state(message.from_user.id)
        if state and state.get("action"):
            action = state["action"]
            target_msg_id = state["target_msg_id"]

            db = await _safe_get_db(client)
            data = {}
            if db:
                try:
                    # Multi-structure connection check
                    collection = db.db["live_edits"] if hasattr(db, "db") else db["live_edits"]
                    data = await collection.find_one({"msg_id": target_msg_id}) or {}
                except Exception as e:
                    log.info(f"[post_manager] DB find_one failed while in edit-state '{action}': {e}")

            if not data: data["msg_id"] = target_msg_id

            if action == "edit_title" and message.text:
                data["title"] = message.text
            elif action == "edit_caption" and (message.text or message.caption):
                data["custom_caption"] = message.text or message.caption
            elif action == "edit_banner":
                data["custom_banner"] = message.photo.file_id if message.photo else message.text
            elif action == "edit_button" and message.text:
                lines = [l for l in message.text.split("\n") if l.strip()]
                valid_buttons = []
                bad_lines = []
                for line in lines:
                    # CRITICAL FIX: pehle sirf "||" (double pipe) accept hota tha.
                    # Agar user ne single "|" bheja ya format thoda alag tha, to
                    # koi bhi line match nahi hoti thi, aur poori list KHAALI []
                    # silently save ho jaati thi — jisse purana button bhi
                    # delete ho jaata tha aur koi error bhi nahi dikhta tha.
                    # Ab hum "||" na milne par "|" bhi try karte hain (fallback),
                    # aur agar phir bhi na mile to us line ko invalid maan ke
                    # user ko clearly bata dete hain, purana data delete nahi karte.
                    sep = "||" if "||" in line else ("|" if "|" in line else None)
                    if not sep:
                        bad_lines.append(line)
                        continue
                    b_txt, b_url = line.split(sep, 1)
                    b_txt, b_url = b_txt.strip(), b_url.strip()
                    if not b_txt or not b_url.startswith(("http://", "https://")):
                        bad_lines.append(line)
                        continue
                    valid_buttons.append({"text": b_txt, "url": b_url})

                if not valid_buttons:
                    # Kuch bhi valid nahi mila — PURANA data mat chhedo,
                    # sirf user ko error dikhao taaki wo dobara sahi format bheje.
                    log.info(f"[post_manager] edit_button: no valid lines parsed from input: {message.text!r}")
                    err_markup = InlineKeyboardMarkup([[InlineKeyboardButton(
                        "‹ ʙᴀᴄᴋ ᴛᴏ ᴍᴇɴᴜ", callback_data=f"inst_cancel_{target_msg_id}"
                    )]])
                    try:
                        await message.delete()
                    except Exception:
                        pass
                    try:
                        await client.edit_message_text(
                            chat_id=message.chat.id,
                            message_id=state["panel_msg_id"],
                            text=(
                                "<blockquote>❌ ɪɴᴠᴀʟɪᴅ ʙᴜᴛᴛᴏɴ ꜰᴏʀᴍᴀᴛ!</blockquote>\n\n"
                                "ᴜsᴇ: <code>Text || https://link.com</code>\n"
                                "(ᴏɴᴇ ᴘᴇʀ ʟɪɴᴇ, ʟɪɴᴋ ᴍᴜsᴛ sᴛᴀʀᴛ ᴡɪᴛʜ http:// ᴏʀ https://)\n\n"
                                "ᴘᴜʀᴀɴᴀ ʙᴜᴛᴛᴏɴ (ᴀɢᴀʀ ᴛʜᴀ) ᴜɴᴛᴏᴜᴄʜᴇᴅ ʜᴇ. sᴇɴᴅ ᴀɢᴀɪɴ ᴄᴏʀʀᴇᴄᴛʟʏ."
                            ),
                            reply_markup=err_markup
                        )
                    except Exception as e:
                        log.info(f"[post_manager] edit_button: failed to show format error: {e}")
                    return
                else:
                    data["custom_buttons"] = valid_buttons
                    if bad_lines:
                        log.info(f"[post_manager] edit_button: some lines skipped (bad format): {bad_lines}")
            elif action == "edit_target" and message.text:
                # CHANGE TARGET: jab original post ka forward_from_chat
                # asli/immediate channel nahi balki uska bhi original source
                # dikhata hai (double-forwarded post case), yahan se admin
                # manually sahi channel + message id de sakta hai.
                new_chat_id, new_live_msg_id, parse_error = await _parse_target_input(client, message.text, log)

                if parse_error:
                    log.info(f"[post_manager] edit_target: parse failed ({parse_error}) for input: {message.text!r}")
                    err_markup = InlineKeyboardMarkup([[InlineKeyboardButton(
                        "‹ ʙᴀᴄᴋ ᴛᴏ ᴍᴇɴᴜ", callback_data=f"inst_cancel_{target_msg_id}"
                    )]])
                    if parse_error == "msg_id_missing":
                        err_text = (
                            "<blockquote>❌ ᴍᴇssᴀɢᴇ ɪᴅ ᴍɪssɪɴɢ!</blockquote>\n\n"
                            "ᴀᴀᴘɴᴇ sɪʀᴀ ᴄʜᴀɴɴᴇʟ/ᴜsᴇʀɴᴀᴍᴇ ᴅɪʏᴀ, ᴍᴇssᴀɢᴇ ɪᴅ ɴᴀʜɪ.\n\n"
                            "sᴇɴᴅ ᴀ ꜰᴜʟʟ ᴛ.ᴍᴇ ʟɪɴᴋ (<code>https://t.me/channelname/123</code>)\n"
                            "ᴏʀ <code>channel_id message_id</code> (<code>-1001234567890 123</code>)\n\n"
                            "ᴘᴜʀᴀɴᴀ ᴛᴀʀɢᴇᴛ (ᴀɢᴀʀ ᴛʜᴀ) ᴜɴᴛᴏᴜᴄʜᴇᴅ ʜᴇ. sᴇɴᴅ ᴀɢᴀɪɴ ᴄᴏʀʀᴇᴄᴛʟʏ."
                        )
                    else:  # "invalid"
                        err_text = (
                            "<blockquote>❌ ɪɴᴠᴀʟɪᴅ ᴛᴀʀɢᴇᴛ!</blockquote>\n\n"
                            "sᴇɴᴅ ᴀ ᴛ.ᴍᴇ ʟɪɴᴋ (<code>https://t.me/c/1234567890/123</code> ᴏʀ <code>https://t.me/channelname/123</code>)\n"
                            "ᴏʀ <code>channel_id message_id</code> (<code>-1001234567890 123</code>)\n\n"
                            "ɪꜰ ʏᴏᴜ ᴜsᴇᴅ ᴀ ᴜsᴇʀɴᴀᴍᴇ, ᴍᴀᴋᴇ sᴜʀᴇ ᴛʜᴇ ʙᴏᴛ ɪs ᴀ ᴍᴇᴍʙᴇʀ/ᴀᴅᴍɪɴ ᴏꜰ ᴛʜᴀᴛ ᴄʜᴀɴɴᴇʟ.\n\n"
                            "ᴘᴜʀᴀɴᴀ ᴛᴀʀɢᴇᴛ (ᴀɢᴀʀ ᴛʜᴀ) ᴜɴᴛᴏᴜᴄʜᴇᴅ ʜᴇ. sᴇɴᴅ ᴀɢᴀɪɴ ᴄᴏʀʀᴇᴄᴛʟʏ."
                        )
                    try:
                        await message.delete()
                    except Exception:
                        pass
                    try:
                        await client.edit_message_text(
                            chat_id=message.chat.id,
                            message_id=state["panel_msg_id"],
                            text=err_text,
                            reply_markup=err_markup
                        )
                    except Exception as e:
                        log.info(f"[post_manager] edit_target: failed to show format error: {e}")
                    return
                else:
                    data["chat_id"] = new_chat_id
                    data["live_msg_id"] = new_live_msg_id
                    log.info(f"[post_manager] edit_target: target changed to chat_id={new_chat_id} msg_id={new_live_msg_id}")

            if db:
                try:
                    collection = db.db["live_edits"] if hasattr(db, "db") else db["live_edits"]
                    await collection.update_one({"msg_id": target_msg_id}, {"$set": data}, upsert=True)
                except Exception as e:
                    log.info(f"[post_manager] DB update_one failed while saving edit-state '{action}': {e}")

            try:
                await message.delete()
            except Exception as e:
                log.info(f"[post_manager] Could not delete user's edit-input message: {e}")

            _edit_states[message.from_user.id] = {"target_msg_id": target_msg_id, "panel_msg_id": state["panel_msg_id"], "ts": datetime.now()}

            try:
                await client.edit_message_text(
                    chat_id=message.chat.id,
                    message_id=state["panel_msg_id"],
                    text=_build_panel_text(data),
                    reply_markup=_build_panel_markup(target_msg_id)
                )
            except Exception as e:
                log.info(f"[post_manager] Failed to edit panel message after '{action}' update: {e}")
            message.stop_propagation()
        else:
            log.info("[post_manager] Not a forward/link and no active edit-state — nothing to do.")
        return

    log.info(f"[post_manager] Valid forward/link detected. Building panel for chat_id={chat_id} msg_id={msg_id}")

    db = await _safe_get_db(client)
    post_time = datetime.now().strftime("%I:%M %p")
    raw_caption = message.caption or message.text or "ɴᴏ ᴄᴀᴘᴛɪᴏɴ"
    title = raw_caption[:40].replace("\n", " ")

    unique_key = f"{chat_id}_{msg_id}"
    link = await _generate_batch_link(client, chat_id, msg_id)

    post_data = {
        "msg_id": unique_key,
        "chat_id": chat_id,
        "live_msg_id": msg_id,
        "title": title,
        "custom_caption": raw_caption,
        "post_time": post_time,
        "custom_banner": "",
        "custom_buttons": [],
        "link": link
    }

    if db:
        try:
            collection = db.db["live_edits"] if hasattr(db, "db") else db["live_edits"]
            await collection.update_one({"msg_id": unique_key}, {"$set": post_data}, upsert=True)
            log.info(f"[post_manager] Saved post_data to DB for key={unique_key}")
        except Exception as e:
            log.info(f"[post_manager] DB save FAILED for key={unique_key}: {e}")
    else:
        log.info("[post_manager] WARNING: _safe_get_db(client) returned None — no DB attribute found on client!")

    try:
        res = await message.reply_text(
            text=_build_panel_text(post_data),
            reply_markup=_build_panel_markup(unique_key)
        )
        log.info(f"[post_manager] Panel sent successfully, panel_msg_id={res.id}")
    except Exception as e:
        log.info(f"[post_manager] FAILED to send panel reply: {e}")
        return

    _edit_states[message.from_user.id] = {"target_msg_id": unique_key, "panel_msg_id": res.id, "ts": datetime.now()}
    message.stop_propagation()

# ═══════════════════════════════════════════════════════════
# PART 3 — RE-ENGINEERED CALLBACK INTERACTION LAYER
# ═══════════════════════════════════════════════════════════

@Client.on_callback_query(filters.regex(r"^inst_(\w+)_(.+)$"), group=-100)
async def on_panel_click(client: Client, cq: CallbackQuery):
    log = client.LOGGER(__name__, client.name)
    # CRITICAL FIX 1: Answer instantly BEFORE doing any DB task to kill browsing bar
    try: await cq.answer()
    except Exception as e: log.info(f"[post_manager] cq.answer() failed: {e}")

    # CRITICAL FIX: is pyrogram build mein CallbackQuery.match attribute exist
    # nahi karta (AttributeError: 'CallbackQuery' object has no attribute 'match').
    # Isliye query.data ko manually re.match se parse karo.
    m = re.match(r"^inst_(\w+)_(.+)$", cq.data)
    if not m:
        return
    action = m.group(1)
    target_msg_id = m.group(2)
    admin_id = cq.from_user.id

    if action == "sync":
        db = await _safe_get_db(client)
        data = None
        if db:
            try:
                collection = db.db["live_edits"] if hasattr(db, "db") else db["live_edits"]
                data = await collection.find_one({"msg_id": target_msg_id})
            except Exception as e:
                log.info(f"[post_manager] sync: DB find_one failed: {e}")

        if not data:
            return await cq.message.reply_text("❌ ᴅᴀᴛᴀ ɴᴏᴛ ꜰᴏᴜɴᴅ ɪɴ ᴅᴀᴛᴀʙᴀsᴇ!")

        chat_id = data["chat_id"]
        live_msg_id = data["live_msg_id"]
        caption = data["custom_caption"]
        banner = data["custom_banner"]
        custom_btns = data.get("custom_buttons", [])

        # CRITICAL CHANGE: pehle agar koi custom button set nahi tha, to
        # code zabardasti ek default "📥 ᴅᴏᴡɴʟᴏᴀᴅ" button laga deta tha —
        # chahe admin ne koi button set hi na kiya ho. Ab agar koi custom
        # button nahi hai, to markup=None rahega (koi button hi nahi
        # dikhega), admin ki marzi respect hogi. Ye Pyrogram mein safe hai —
        # reply_markup=None ka matlab "koi inline keyboard nahi".
        if custom_btns:
            buttons = [[InlineKeyboardButton(btn["text"], url=btn["url"])] for btn in custom_btns]
            markup = InlineKeyboardMarkup(buttons)
        else:
            markup = None

        try:
            if banner:
                await client.edit_message_media(
                    chat_id=chat_id,
                    message_id=live_msg_id,
                    media=InputMediaPhoto(media=banner, caption=caption),
                    reply_markup=markup
                )
            else:
                try:
                    await client.edit_message_text(chat_id=chat_id, message_id=live_msg_id, text=caption, reply_markup=markup)
                except MessageNotModified:
                    await client.edit_message_reply_markup(chat_id=chat_id, message_id=live_msg_id, reply_markup=markup)
            await cq.message.reply_text("🚀 ʟɪᴠᴇ sʏɴᴄ sᴜᴄᴄᴇssꜰᴜʟ!")
        except Exception as e:
            log.info(f"[post_manager] sync FAILED: {e}")
            await cq.message.reply_text(f"❌ sʏɴᴄ ꜰᴀɪʟᴇᴅ: {str(e)[:50]}")
        return

    _edit_states[admin_id] = {
        "target_msg_id": target_msg_id,
        "panel_msg_id": cq.message.id,
        "action": f"edit_{action}",
        "ts": datetime.now()
    }

    prompts = {
        "title": "<blockquote>⌨️ ᴘʟᴇᴀsᴇ sᴇɴᴅ ʏᴏᴜʀ ɴᴇᴡ ᴛɪᴛʟᴇ...</blockquote>",
        "caption": "<blockquote>⌨️ ᴘʟᴇᴀsᴇ sᴇɴᴅ ʏᴏᴜʀ ɴᴇᴡ ᴄᴀᴘᴛɪᴏɴ...</blockquote>",
        "banner": "<blockquote>🖼️ ᴘʟᴇᴀsᴇ sᴇɴᴅ ʏᴏᴜʀ ɴᴇᴡ ʙᴀɴɴᴇʀ ᴘʜᴏᴛᴏ ᴏʀ ᴜʀʟ...</blockquote>",
        "button": "<blockquote>🔗 ᴘʟᴇᴀsᴇ sᴇɴᴅ ᴜʀʟ ʙᴜᴛᴛᴏɴs ɪɴ ꜰᴏʀᴍᴀᴛ:\n\n<code>Text 1 || Link 1\nText 2 || Link 2</code></blockquote>",
        "target": (
            "<blockquote>🎯 ᴘʟᴇᴀsᴇ sᴇɴᴅ ᴛʜᴇ ᴄᴏʀʀᴇᴄᴛ ᴛᴀʀɢᴇᴛ ᴍᴇssᴀɢᴇ:</blockquote>\n\n"
            "sᴇɴᴅ ᴛʜᴇ ᴛ.ᴍᴇ ʟɪɴᴋ ᴏꜰ ᴛʜᴇ ᴇxᴀᴄᴛ ᴘᴏsᴛ\n"
            "(<code>https://t.me/c/1234567890/123</code> ᴏʀ <code>https://t.me/channelname/123</code>)\n\n"
            "ᴏʀ sᴇɴᴅ <code>channel_id message_id</code>\n"
            "(<code>-1001234567890 123</code> ᴏʀ <code>channelname 123</code>)\n\n"
            "⚠️ ᴍᴇssᴀɢᴇ ɪᴅ ᴀʟᴡᴀʏs ʀᴇǫᴜɪʀᴇᴅ — ʙᴏᴛ ᴍᴜsᴛ ʙᴇ ᴀ ᴍᴇᴍʙᴇʀ ᴏꜰ ᴛʜᴀᴛ ᴄʜᴀɴɴᴇʟ ɪꜰ ᴜsɪɴɢ ᴜsᴇʀɴᴀᴍᴇ."
        )
    }

    cancel_markup = InlineKeyboardMarkup([[InlineKeyboardButton("‹ ʙᴀᴄᴋ ᴛᴏ ᴍᴇɴᴜ", callback_data=f"inst_cancel_{target_msg_id}")]])

    # CRITICAL FIX 2: If database was empty, show fallback text instead of locking up
    db = await _safe_get_db(client)
    data = {}
    if db:
        try:
            collection = db.db["live_edits"] if hasattr(db, "db") else db["live_edits"]
            data = await collection.find_one({"msg_id": target_msg_id}) or {}
        except Exception as e:
            log.info(f"[post_manager] on_panel_click: DB find_one failed: {e}")

    try:
        await cq.message.edit_text(text=prompts.get(action, "<blockquote>⌨️ ᴘʟᴇᴀsᴇ sᴇɴᴅ...</blockquote>"), reply_markup=cancel_markup)
    except Exception as e:
        log.info(f"[post_manager] on_panel_click: edit_text failed: {e}")

@Client.on_callback_query(filters.regex(r"^inst_cancel_(.+)$"), group=-100)
async def on_input_cancel(client: Client, cq: CallbackQuery):
    log = client.LOGGER(__name__, client.name)
    try: await cq.answer()
    except Exception as e: log.info(f"[post_manager] cancel: cq.answer() failed: {e}")

    # CRITICAL FIX: cq.match yahan bhi exist nahi karta — re.match se parse karo
    m = re.match(r"^inst_cancel_(.+)$", cq.data)
    if not m:
        return
    target_msg_id = m.group(1)
    _edit_states.pop(cq.from_user.id, None)

    db = await _safe_get_db(client)
    data = {}
    if db:
        try:
            collection = db.db["live_edits"] if hasattr(db, "db") else db["live_edits"]
            data = await collection.find_one({"msg_id": target_msg_id}) or {}
        except Exception as e:
            log.info(f"[post_manager] cancel: DB find_one failed: {e}")
    await cq.message.edit_text(text=_build_panel_text(data), reply_markup=_build_panel_markup(target_msg_id))

@Client.on_callback_query(filters.regex("^inst_home$"), group=-100)
async def on_home_click(client: Client, cq: CallbackQuery):
    log = client.LOGGER(__name__, client.name)
    try: await cq.answer()
    except Exception as e: log.info(f"[post_manager] home: cq.answer() failed: {e}")

    _edit_states.pop(cq.from_user.id, None)
    await cq.message.edit_text("<blockquote>🏠 ᴡᴇʟᴄᴏᴍê ʙᴀᴄᴋ ᴛᴏ ʜᴏᴍᴇ ᴍᴇɴᴜ</blockquote>")
