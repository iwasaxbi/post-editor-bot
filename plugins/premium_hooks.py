"""
═══════════════════════════════════════════════════════════
✅ PREMIUM HOOK SYSTEM — plugins/premium_hooks.py
═══════════════════════════════════════════════════════════
Ye file standalone hai. Iska core function `check_and_track_usage()`
hai — jahan bhi file user ko deliver hoti hai (start.py me), wahan
ye function call karna hai file dene SE PEHLE.

Flow:
  User file maangta hai
        ↓
  check_and_track_usage(client, user_id) call karo
        ↓
  Owner/Admin hai? → (True, {"is_premium": True}) → seedha file do
        ↓ NO
  Premium hai? → (True, None) → seedha file do, wait mat karo
        ↓ NO
  Aaj ka limit khatam ho gaya? → (False, nudge_data) → file MAT do,
                                   nudge message bhej do
        ↓ NO (limit baaki hai)
  (True, wait_seconds) → wait_seconds dikhao phir file do
"""

from pyrogram import Client, filters
from pyrogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
import asyncio
import random


# ════════════════════════════════════════════════
# 🎯 CORE FUNCTION — Integration ke liye ye use hoga
# ════════════════════════════════════════════════

async def check_and_track_usage(client: Client, user_id: int):
    """
    File deliver karne SE PEHLE ye call karo.

    Returns: (allowed: bool, extra: dict | int | None)
      - Owner/Admin          → (True, {"is_premium": True})
      - Premium user         → (True, {"is_premium": True})
      - Free, credit use hua → (True, {"is_premium": False, "wait_seconds": 0, "used": int, "limit": int, "credit_used": True})
      - Free, limit baaki    → (True, {"is_premium": False, "wait_seconds": int, "used": int, "limit": int})
      - Free, limit khatam   → (False, {"used": int, "limit": int})
    """
    if user_id in client.admins:
        return True, {"is_premium": True}

    db = client.mongodb

    if await db.is_pro(user_id):
        return True, {"is_premium": True}

    limit = await db.get_daily_limit()
    used_before = await db.get_daily_usage(user_id)

    if used_before >= limit:
        # Credit hai to use karo — wait bhi nahi, limit bhi nahi
        credit_used = await db.use_refer_credit(user_id)
        if credit_used:
            return True, {
                "is_premium": False,
                "wait_seconds": 0,
                "used": used_before,
                "limit": limit,
                "credit_used": True
            }
        return False, {"used": used_before, "limit": limit}

    new_count = await db.increment_daily_usage(user_id)
    wait_seconds = await db.get_free_wait_seconds()

    return True, {
        "is_premium": False,
        "wait_seconds": wait_seconds,
        "used": new_count,
        "limit": limit,
        "credit_used": False
    }

   
# ════════════════════════════════════════════════
# 🎲 WAIT_TIMER RANDOM PHOTO HELPER
# ════════════════════════════════════════════════

async def _get_wait_timer_photo(client: Client) -> str | None:
    """
    WAIT_TIMER pool se ek random photo file_id/url uthao.
    Pool empty ho to None return karega (caller fallback text-only chalega).
    """
    try:
        pool = await client.mongodb.get_random_photos("WAIT_TIMER")
    except Exception:
        pool = []
    if not pool:
        return None
    return random.choice(pool)


async def show_wait_timer(client: Client, chat_id: int, wait_seconds: int, used: int, limit: int):
    """
    Free user ko file milne se pehle countdown dikhata hai.
    Minimal, Kafka-bot-style small-caps text — no progress bar, no clutter.
    Ab ek random anime image (WAIT_TIMER pool se) ke saath bhejta hai.
    Pool empty ho to plain text fallback.
    used/limit params signature compatibility ke liye rakhe hain.
    """
    if wait_seconds <= 0:
        return

    def _timer_text(n: int) -> str:
        return (
            f"<blockquote>✦ ᴜɴʟᴏᴄᴋɪɴɢ ʏᴏᴜʀ ꜰɪʟᴇ... {n}s</blockquote>\n\n"
            "✦ ᴘʀᴇᴍɪᴜᴍ ᴍᴇᴍʙᴇʀs sᴋɪᴘ ᴛʜᴇ ᴡᴀɪᴛ"
        )

    photo = await _get_wait_timer_photo(client)

    if photo:
        try:
            msg = await client.send_photo(chat_id=chat_id, photo=photo, caption=_timer_text(wait_seconds))
        except Exception:
            photo = None
            msg = await client.send_message(chat_id=chat_id, text=_timer_text(wait_seconds))
    else:
        msg = await client.send_message(chat_id=chat_id, text=_timer_text(wait_seconds))

    for remaining in range(wait_seconds - 1, -1, -1):
        await asyncio.sleep(1)
        if remaining > 0:
            try:
                if photo:
                    await msg.edit_caption(_timer_text(remaining))
                else:
                    await msg.edit_text(_timer_text(remaining))
            except Exception:
                pass

    try:
        await msg.delete()
    except Exception:
        pass


# ════════════════════════════════════════════════
# 🔥 SMART NUDGE — limit hit hone par
# ════════════════════════════════════════════════

async def send_limit_nudge(client: Client, chat_id: int, used: int, limit: int):
    """
    Jab free user ka daily limit khatam ho jaye, ye message bhejo.
    File deliver MAT karna is case me.
    """
    text = (
        "<blockquote>✦ ʏᴏᴜ'ᴠᴇ ᴜɴʟᴏᴄᴋᴇᴅ ᴀʟʟ ꜰʀᴇᴇ ꜰɪʟᴇs ꜰᴏʀ ᴛᴏᴅᴀʏ\n"
        "ᴄᴏᴍᴇ ʙᴀᴄᴋ ᴛᴏᴍᴏʀʀᴏᴡ ꜰᴏʀ ᴍᴏʀᴇ</blockquote>\n\n"
        "✦ ᴘʀᴇᴍɪᴜᴍ ᴍᴇᴍʙᴇʀs ɢᴇᴛ ᴜɴʟɪᴍɪᴛᴇᴅ ᴀᴄᴄᴇss, ᴀɴʏᴛɪᴍᴇ"
    )

    markup = InlineKeyboardMarkup([
        [InlineKeyboardButton("ᴘʀᴇᴍɪᴜᴍ", callback_data="ph_plans")],
        [InlineKeyboardButton("ᴄʟᴏsᴇ", callback_data="ph_close")],
    ])

    photo = await _get_wait_timer_photo(client)

    if photo:
        try:
            await client.send_photo(chat_id=chat_id, photo=photo, caption=text, reply_markup=markup)
            return
        except Exception:
            pass

    await client.send_message(chat_id=chat_id, text=text, reply_markup=markup)


# ════════════════════════════════════════════════
# 📊 COMPARISON TABLE — /plans command
# ════════════════════════════════════════════════

async def _build_comparison_text(client: Client) -> str:
    db = client.mongodb
    limit = await db.get_daily_limit()
    wait = await db.get_free_wait_seconds()

    return (
        "✦ ꜰʀᴇᴇ ᴠs ᴘʀᴇᴍɪᴜᴍ\n\n"
        "<code>"
        f"             ꜰʀᴇᴇ      ᴘʀᴇᴍɪᴜᴍ\n"
        f"ꜰɪʟᴇs/ᴅᴀʏ    {str(limit):<10}∞\n"
        f"ᴡᴀɪᴛ         {str(wait)+'s':<10}0s\n"
        "ꜰ-ꜱᴜʙ        ᴀʟʟ       1 ᴄʜᴀɴɴᴇʟ\n"
        "sɪᴢᴇ         2ɢʙ       ᴜɴʟɪᴍɪᴛᴇᴅ\n"
        "ᴀᴅs          ʏᴇs       ɴᴏɴᴇ"
        "</code>\n\n"
        "✦ ɴᴏ ᴄᴏᴜɴᴛᴅᴏᴡɴ. ɴᴏ ᴀᴅs. ɴᴏ ᴡᴀɪᴛɪɴɢ.\n"
        "ᴊᴜsᴛ ᴛᴀᴘ ᴀɴᴅ ᴅᴏᴡɴʟᴏᴀᴅ — ᴀɴʏᴛɪᴍᴇ, ᴀɴʏ ꜰɪʟᴇ.\n\n"
        "ᴄʜᴏᴏsᴇ ʏᴏᴜʀ ᴘʟᴀɴ:"
    )


def _plans_markup_p1() -> InlineKeyboardMarkup:
    """Page 1: Bronze + Silver"""
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("ʙʀᴏɴᴢᴇ", callback_data="ph_plan_bronze")],
        [InlineKeyboardButton("sɪʟᴠᴇʀ", callback_data="ph_plan_silver")],
        [
            InlineKeyboardButton("ʜᴏᴍᴇ", callback_data="home"),
            InlineKeyboardButton("ɴᴇxᴛ →", callback_data="ph_plans_p2"),
        ],
    ])


def _plans_markup_p2() -> InlineKeyboardMarkup:
    """Page 2: Gold + Diamond"""
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("ɢᴏʟᴅ", callback_data="ph_plan_gold")],
        [InlineKeyboardButton("ᴅɪᴀᴍᴏɴᴅ", callback_data="ph_plan_diamond")],
        [
            InlineKeyboardButton("← ʙᴀᴄᴋ", callback_data="ph_plans_p1"),
            InlineKeyboardButton("ʜᴏᴍᴇ", callback_data="home"),
        ],
    ])


@Client.on_message(filters.private & filters.command("plans"))
async def plans_command(client: Client, message: Message):
    text = await _build_comparison_text(client)
    await message.reply_text(text, reply_markup=_plans_markup_p1(), quote=True)


@Client.on_callback_query(filters.regex(r"^ph_plans$"))
async def on_plans_callback(client: Client, cq: CallbackQuery):
    text = await _build_comparison_text(client)
    try:
        await cq.message.edit_text(text, reply_markup=_plans_markup_p1())
    except Exception:
        await client.send_message(cq.from_user.id, text, reply_markup=_plans_markup_p1())
    await cq.answer()


@Client.on_callback_query(filters.regex(r"^ph_plans_p1$"))
async def on_plans_p1(client: Client, cq: CallbackQuery):
    text = await _build_comparison_text(client)
    try:
        await cq.message.edit_text(text, reply_markup=_plans_markup_p1())
    except Exception:
        await client.send_message(cq.from_user.id, text, reply_markup=_plans_markup_p1())
    await cq.answer()


@Client.on_callback_query(filters.regex(r"^ph_plans_p2$"))
async def on_plans_p2(client: Client, cq: CallbackQuery):
    text = await _build_comparison_text(client)
    try:
        await cq.message.edit_text(text, reply_markup=_plans_markup_p2())
    except Exception:
        await client.send_message(cq.from_user.id, text, reply_markup=_plans_markup_p2())
    await cq.answer()


@Client.on_callback_query(filters.regex(r"^ph_close$"))
async def on_close_callback(client: Client, cq: CallbackQuery):
    try:
        await cq.message.delete()
    except Exception:
        pass
    await cq.answer()


# ════════════════════════════════════════════════
# 💰 PLAN DETAILS + PAYMENT FLOW
# ════════════════════════════════════════════════

PLAN_DETAILS = {
    "bronze": {"name": "ʙʀᴏɴᴢᴇ", "price": 29, "days": 7},
    "silver": {"name": "sɪʟᴠᴇʀ", "price": 79, "days": 30},
    "gold":   {"name": "ɢᴏʟᴅ",   "price": 199, "days": 90},
    "diamond":{"name": "ᴅɪᴀᴍᴏɴᴅ","price": 349, "days": 180},
}

QR_FILE_ID = ""  # /setqr command se set karo
PAYMENT_CONTACTS = ["@AXBIERA"]


def _plan_detail_text(plan_key: str) -> str:
    plan = PLAN_DETAILS[plan_key]
    per_day = round(plan["price"] / plan["days"], 1)
    return (
        f"<blockquote>✦ {plan['name']} ᴘʟᴀɴ</blockquote>\n\n"
        f"ᴘʀɪᴄᴇ        <b>₹{plan['price']}</b>\n"
        f"ᴅᴜʀᴀᴛɪᴏɴ     <b>{plan['days']} ᴅᴀʏs</b>\n"
        f"ᴘᴇʀ ᴅᴀʏ      ~₹{per_day}\n\n"
        "✦ ᴜɴʟɪᴍɪᴛᴇᴅ ꜰɪʟᴇs\n"
        "✦ 0s ᴡᴀɪᴛ\n"
        "✦ ꜰᴏʀᴄᴇ-sᴜʙ ᴊᴜsᴛ 1 ᴄʜᴀɴɴᴇʟ\n"
        "✦ ᴀᴅs-ꜰʀᴇᴇ\n\n"
        "ʀᴇᴀᴅʏ ᴛᴏ ᴜᴘɢʀᴀᴅᴇ?"
    )


def _plan_detail_markup(plan_key: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("ʙᴜʏ ɴᴏᴡ", callback_data=f"ph_buy_{plan_key}")],
        [InlineKeyboardButton("ʙᴀᴄᴋ", callback_data="ph_plans")],
    ])


def _payment_caption(plan_key: str) -> str:
    plan = PLAN_DETAILS[plan_key]
    contacts = " ᴏʀ ".join(PAYMENT_CONTACTS)
    return (
        f"<blockquote>✦ {plan['name']} ᴘʟᴀɴ — ₹{plan['price']}</blockquote>\n\n"
        f"1. sᴄᴀɴ ᴛʜᴇ QR ᴀɴᴅ ᴘᴀʏ ₹{plan['price']}\n"
        f"2. sᴇɴᴅ ᴛʜᴇ sᴄʀᴇᴇɴsʜᴏᴛ ᴛᴏ: {contacts}\n"
        "3. ᴘʟᴀɴ ᴀᴄᴛɪᴠᴀᴛᴇs ɪɴ ᴀ ꜰᴇᴡ ᴍɪɴᴜᴛᴇs"
    )


def _payment_markup() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("ʙᴀᴄᴋ", callback_data="ph_plans")],
        [InlineKeyboardButton("ᴄʟᴏsᴇ", callback_data="ph_close")],
    ])


@Client.on_callback_query(filters.regex(r"^ph_plan_(bronze|silver|gold|diamond)$"))
async def on_plan_detail(client: Client, cq: CallbackQuery):
    plan_key = cq.data.split("_")[-1]
    text = _plan_detail_text(plan_key)
    markup = _plan_detail_markup(plan_key)
    try:
        await cq.message.edit_text(text, reply_markup=markup)
    except Exception:
        await client.send_message(cq.from_user.id, text, reply_markup=markup)
    await cq.answer()


@Client.on_callback_query(filters.regex(r"^ph_buy_(bronze|silver|gold|diamond)$"))
async def on_buy_plan(client: Client, cq: CallbackQuery):
    plan_key = cq.data.split("_")[-1]

    db = client.mongodb
    qr_file_id = await db.get_bot_setting("payment_qr_file_id", default=QR_FILE_ID)

    caption = _payment_caption(plan_key)
    markup = _payment_markup()

    if not qr_file_id:
        await cq.answer("⚠️ QR abhi set nahi hua, admin se contact karo!", show_alert=True)
        return

    try:
        await cq.message.delete()
    except Exception:
        pass

    try:
        await client.send_photo(
            chat_id=cq.from_user.id,
            photo=qr_file_id,
            caption=caption,
            reply_markup=markup,
        )
    except Exception as e:
        client.LOGGER(__name__, client.name).warning(f"[premium_hooks] QR send failed: {e}")
        await client.send_message(cq.from_user.id, caption, reply_markup=markup)

    await cq.answer()


@Client.on_message(filters.private & filters.command("setqr") & filters.reply)
async def set_payment_qr(client: Client, message: Message):
    """
    Admin QR image ko reply karke /setqr bheje — uska file_id DB me save ho jata hai.
    Sirf admins use kar sakte hain.
    """
    if message.from_user.id not in client.admins:
        return

    replied = message.reply_to_message
    if not replied or not replied.photo:
        return await message.reply("⚠️ QR ᴄᴏᴅᴇ ᴋɪ ᴘʜᴏᴛᴏ ᴋᴏ ʀᴇᴘʟʏ ᴋᴀʀᴋᴇ /setqr ʙʜᴇᴊᴏ!")

    file_id = replied.photo.file_id
    await client.mongodb.update_bot_setting("payment_qr_file_id", file_id)
    await message.reply("✅ ᴘᴀʏᴍᴇɴᴛ QR sᴜᴄᴄᴇssꜰᴜʟʟʏ sᴇᴛ ʜᴏ ɢᴀʏᴀ!")