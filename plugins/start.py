import asyncio
import random
import time

from pyrogram import Client, filters
from pyrogram.types import Message, InlineKeyboardMarkup, InlineKeyboardButton

from config import MSG_EFFECT, OWNER_ID, MESSAGES
from helper.bot_api import api_btn
from helper.helper_func import (
    force_sub,
    track_menu,
    send_or_edit_menu,
    clear_pending_listener,
)

# RAM cache for random photo pools (invalidated immediately on settings edit)
_PHOTO_CACHE = {}
_PHOTO_CACHE_TTL = 120

# Anti-loop / anti-spam guard for /start
_START_COOLDOWN = {}
_START_COOLDOWN_SEC = 2.0
_LAST_START_MSG_ID = {}

_DEFAULT_START_CAPTION = (
    "<blockquote>✦ ʜᴇʏ {username}</blockquote>\n\n"
    "◈ ᴇᴅɪᴛ ᴀɴʏ ᴄʜᴀɴɴᴇʟ ᴘᴏsᴛ — ᴛᴇxᴛ, ᴄᴀᴘᴛɪᴏɴ, ʙᴀɴɴᴇʀ &amp; ɪɴʟɪɴᴇ ʙᴜᴛᴛᴏɴs.\n"
    "› ꜰᴏʀᴡᴀʀᴅ ᴀ ᴄʜᴀɴɴᴇʟ ᴘᴏsᴛ ᴏʀ sᴇɴᴅ /edit ᴛᴏ ɢᴇᴛ sᴛᴀʀᴛᴇᴅ."
)


def invalidate_photo_cache(photo_type: str | None = None):
    if photo_type:
        _PHOTO_CACHE.pop(photo_type, None)
    else:
        _PHOTO_CACHE.clear()


async def _pick_random_photo(client, photo_type: str, fallback_key: str) -> str:
    now = time.monotonic()
    entry = _PHOTO_CACHE.get(photo_type)

    if not entry or (now - entry["ts"]) >= _PHOTO_CACHE_TTL:
        pool = []
        try:
            pool = await client.mongodb.get_random_photos(photo_type) or []
        except Exception as e:
            client.LOGGER(__name__, client.name).warning(
                f"Random photo pool fetch failed for {photo_type}: {e}"
            )

        entry = {
            "pool": list(pool),
            "last": entry["last"] if entry else None,
            "ts": now,
        }
        _PHOTO_CACHE[photo_type] = entry

    pool = entry["pool"]
    if pool:
        choices = [p for p in pool if p != entry["last"]] if len(pool) > 1 else pool
        chosen = random.choice(choices or pool)
        entry["last"] = chosen
        return chosen

    return client.messages.get(fallback_key) or MESSAGES.get(fallback_key, "")


def _get_start_caption(client: Client, user) -> str:
    template = client.messages.get("START") or MESSAGES.get("START") or _DEFAULT_START_CAPTION

    first_name = user.first_name or "there"
    last_name = user.last_name or ""
    username = f"@{user.username}" if user.username else first_name

    return (
        template
        .replace("{first}", first_name)
        .replace("{last}", last_name)
        .replace("{username}", username)
        .replace("{mention}", user.mention)
        .replace("{id}", str(user.id))
    )


async def _sync_user_bg(client: Client, user):
    user_id = user.id
    try:
        present = await client.mongodb.present_user(user_id)
        if not present:
            await client.mongodb.add_user(
                user_id,
                username=user.username,
                first_name=user.first_name,
            )
        else:
            await client.mongodb.update_user_info(
                user_id,
                username=user.username,
                first_name=user.first_name,
            )
    except Exception as e:
        client.LOGGER(__name__, client.name).warning(f"Background user sync error: {e}")


@Client.on_message(filters.command("start") & filters.private & filters.incoming, group=-1)
@force_sub
async def start_command(client: Client, message: Message):
    user = message.from_user
    if not user or user.is_bot or getattr(message, "outgoing", False):
        return

    user_id = user.id
    now = time.monotonic()

    # Drop duplicate message_id or rapid loop triggers
    if message.id and _LAST_START_MSG_ID.get(user_id) == message.id:
        message.stop_propagation()
        return
    if (now - _START_COOLDOWN.get(user_id, 0.0)) < _START_COOLDOWN_SEC:
        message.stop_propagation()
        return

    _START_COOLDOWN[user_id] = now
    if message.id:
        _LAST_START_MSG_ID[user_id] = message.id

    client.LOGGER(__name__, client.name).info(f"/start RECEIVED from {user_id}")

    asyncio.create_task(clear_pending_listener(client, user_id))

    try:
        if await client.mongodb.is_banned(user_id):
            await client.send_message(
                chat_id=message.chat.id,
                text="<b>✕ ʏᴏᴜ ʜᴀᴠᴇ ʙᴇᴇɴ ʙᴀɴɴᴇᴅ ꜰʀᴏᴍ ᴜsɪɴɢ ᴛʜɪs ʙᴏᴛ.</b>",
            )
            message.stop_propagation()
            return
    except Exception as e:
        client.LOGGER(__name__, client.name).warning(f"Ban check failed for {user_id}: {e}")

    if message.id:
        asyncio.create_task(message.delete())
    asyncio.create_task(_sync_user_bg(client, user))

    api_buttons = []
    fallback_buttons = []

    if user_id in client.admins or user_id == OWNER_ID:
        api_buttons.append([api_btn("⚙ sᴇᴛᴛɪɴɢs", callback_data="settings")])
        fallback_buttons.append([InlineKeyboardButton("⚙ sᴇᴛᴛɪɴɢs", callback_data="settings")])

    api_buttons.append([
        api_btn("◈ ʜᴏᴡ ᴛᴏ ᴜsᴇ", callback_data="how_to_use", style="primary"),
        api_btn("❖ ᴄʜᴀɴɴᴇʟs", callback_data="channels_menu", style="primary"),
    ])
    api_buttons.append([
        api_btn("✕ ᴄʟᴏsᴇ ɪᴛ", callback_data="close", style="danger"),
    ])

    fallback_buttons.append([
        InlineKeyboardButton("◈ ʜᴏᴡ ᴛᴏ ᴜsᴇ", callback_data="how_to_use"),
        InlineKeyboardButton("❖ ᴄʜᴀɴɴᴇʟs", callback_data="channels_menu"),
    ])
    fallback_buttons.append([
        InlineKeyboardButton("✕ ᴄʟᴏsᴇ ɪᴛ", callback_data="close"),
    ])

    start_caption = _get_start_caption(client, user)
    start_photo = await _pick_random_photo(client, "START", "START_PHOTO")

    try:
        await send_or_edit_menu(
            client=client,
            chat_id=message.chat.id,
            user_id=user_id,
            photo=start_photo,
            caption=start_caption,
            api_keyboard=api_buttons,
            fallback_keyboard=fallback_buttons,
            message_effect_id=MSG_EFFECT,
            force_new=True,
        )
    except Exception as e:
        client.LOGGER(__name__, client.name).warning(
            f"send_or_edit_menu with photo failed on /start: {e}"
        )
        try:
            await send_or_edit_menu(
                client=client,
                chat_id=message.chat.id,
                user_id=user_id,
                photo="",
                caption=start_caption,
                api_keyboard=api_buttons,
                fallback_keyboard=fallback_buttons,
                message_effect_id=None,
                force_new=True,
            )
        except Exception as fallback_e:
            client.LOGGER(__name__, client.name).error(
                f"Start menu text fallback also failed: {fallback_e}"
            )
            sent = await client.send_message(
                chat_id=message.chat.id,
                text=start_caption,
                reply_markup=InlineKeyboardMarkup(fallback_buttons),
                disable_web_page_preview=True,
            )
            track_menu(user_id, sent.id)

    message.stop_propagation()