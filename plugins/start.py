from helper.helper_func import force_sub, track_menu, send_or_edit_menu, clear_pending_listener
from helper.bot_api import api_btn
from pyrogram import Client, filters
from pyrogram.types import Message, InlineKeyboardMarkup, InlineKeyboardButton
import random
import asyncio
import time
from config import MSG_EFFECT, OWNER_ID, MESSAGES


# 2-minute RAM cache for start/menu photos
_PHOTO_CACHE = {}
_PHOTO_CACHE_TTL = 120


async def _pick_random_photo(client, photo_type: str, fallback_key: str) -> str:
    now = time.monotonic()
    entry = _PHOTO_CACHE.get(photo_type)

    if not entry or (now - entry["ts"]) >= _PHOTO_CACHE_TTL:
        pool = []
        try:
            pool = await client.mongodb.get_random_photos(photo_type) or []
        except Exception as e:
            client.LOGGER(__name__, client.name).warning(f"Random photo pool fetch failed for {photo_type}: {e}")

        fallback = ""
        if not pool:
            try:
                fallback = await client.mongodb.get_message_setting(fallback_key, default="")
            except Exception:
                fallback = ""

        entry = {
            "pool": list(pool),
            "fallback": fallback,
            "last": entry["last"] if entry else None,
            "ts": now,
        }
        _PHOTO_CACHE[photo_type] = entry

    pool = entry["pool"]
    if pool:
        if len(pool) > 1:
            choices = [p for p in pool if p != entry["last"]] or pool
        else:
            choices = pool
        chosen = random.choice(choices)
        entry["last"] = chosen
        return chosen

    return entry["fallback"]


async def _sync_user_bg(client: Client, user):
    user_id = user.id
    try:
        present = await client.mongodb.present_user(user_id)
        if not present:
            await client.mongodb.add_user(
                user_id,
                username=user.username,
                first_name=user.first_name
            )
        else:
            await client.mongodb.update_user_info(
                user_id,
                username=user.username,
                first_name=user.first_name
            )
    except Exception as e:
        client.LOGGER(__name__, client.name).warning(f"Background user sync error: {e}")


@Client.on_message(filters.command('start') & filters.private, group=-1)
@force_sub
async def start_command(client: Client, message: Message):
    client.LOGGER(__name__, client.name).info(f"🔔 /start RECEIVED from {message.from_user.id}")
    user_id = message.from_user.id

    asyncio.create_task(clear_pending_listener(client, user_id))
    asyncio.create_task(message.delete())

    is_banned = await client.mongodb.is_banned(user_id)
    if is_banned:
        return await message.reply("**You have been banned from using this bot!**")

    asyncio.create_task(_sync_user_bg(client, message.from_user))

    api_buttons = []
    fallback_buttons = []

    if user_id in client.admins or user_id == OWNER_ID:
        api_buttons.append([
            api_btn("⚙ sᴇᴛᴛɪɴɢs", callback_data="settings"),
            api_btn("◎ ᴘʀᴇᴠɪᴇᴡ", callback_data="preview_menu")
        ])
        fallback_buttons.append([
            InlineKeyboardButton("⚙ sᴇᴛᴛɪɴɢs", callback_data="settings"),
            InlineKeyboardButton("◎ ᴘʀᴇᴠɪᴇᴡ", callback_data="preview_menu")
        ])

    api_buttons.append([
        api_btn("◈ ʜᴏᴡ ᴛᴏ ᴜsᴇ", callback_data="how_to_use", style="primary"),
        api_btn("❖ ᴄʜᴀɴɴᴇʟs", callback_data="channels_menu", style="primary")
    ])
    api_buttons.append([
        api_btn("✕ ᴄʟᴏsᴇ ɪᴛ", callback_data="close", style="danger")
    ])

    fallback_buttons.append([
        InlineKeyboardButton("◈ ʜᴏᴡ ᴛᴏ ᴜsᴇ", callback_data="how_to_use"),
        InlineKeyboardButton("❖ ᴄʜᴀɴɴᴇʟs", callback_data="channels_menu")
    ])
    fallback_buttons.append([
        InlineKeyboardButton("✕ ᴄʟᴏsᴇ ɪᴛ", callback_data="close")
    ])

    # BUG FIX #1: this used to be a hardcoded "ꜰɪʟᴇ sʜ