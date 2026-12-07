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

# 2-minute RAM cache for start/menu photos
_PHOTO_CACHE = {}
_PHOTO_CACHE_TTL = 120

_DEFAULT_START_CAPTION = (
    "<b>›› ʜᴇʏ {first}</b>\n\n"
    "<blockquote>"
    "◈ ᴇᴅɪᴛ ᴀɴʏ ᴄʜᴀɴɴᴇʟ ᴘᴏsᴛ — ᴛᴇxᴛ, ᴄᴀᴘᴛɪᴏɴ, ʙᴀɴɴᴇʀ &amp; ɪɴʟɪɴᴇ ʙᴜᴛᴛᴏɴs.\n"
    "› sᴇɴᴅ /edit ᴛᴏ ɢᴇᴛ sᴛᴀʀᴛᴇᴅ."
    "</blockquote>"
)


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

        fallback = ""
        if not pool:
            try:
                fallback = await client.mongodb.get_message_setting(fallback_key, default="")
            except Exception:
                fallback = ""
            if not fallback:
                fallback = client.messages.get(fallback_key) or MESSAGES.get(fallback_key, "")

        entry = {
            "pool": list(pool),
            "fallback": fallback,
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

    return entry["fallback"]


async def _get_start_caption(client: Client, user) -> str:
    template = ""
    try:
        template = await client.mongodb.get_message_setting("START", default="")
    except Exception:
        template = ""

    if not template:
        template = client.messages.get("START") or MESSAGES.get("START") or _DEFAULT_START_CAPTION

    first_name = user.first_name or "there"
    last_name = user.last_name or ""
    username = f"@{user.username}" if user.username else ""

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


@Client.on_message(filters.command("start") & filters.private, group=-1)
@force_sub
async def start_command(client: Client, message: Message):
    user = message.from_user
    user_id = user.id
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

    asyncio.create_task(message.delete())
    asyncio.create_task(_sync_user_bg(client, user))

    api_buttons = []
    fallback_buttons = []

    if user_id in client.admins or user_id == OWNER_ID:
        api_buttons.append([
            api_btn("⚙ sᴇᴛᴛɪɴɢs", callback_data="settings"),
            api_btn("◎ ᴘʀᴇᴠɪᴇᴡ", callback_data="preview_menu"),
        ])
        fallback_buttons.append([
            InlineKeyboardButton("⚙ sᴇᴛᴛɪɴɢs", callback_data="settings"),
            InlineKeyboardButton("◎ ᴘʀᴇᴠɪᴇᴡ", callback_data="preview_menu"),
        ])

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

    start_caption = await _get_start_caption(client, user)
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