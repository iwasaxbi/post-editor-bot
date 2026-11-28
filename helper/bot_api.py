import aiohttp
from config import TOKEN

API_BASE = f"https://api.telegram.org/bot{TOKEN}"


def api_btn(text: str, callback_data: str = None, url: str = None, style: str = None) -> dict:
    """Telegram Bot API inline button dict.
    style: 'primary' (Blue), 'danger' (Red), ya None (Default Black/Dark)
    """
    button = {"text": text}
    if callback_data:
        button["callback_data"] = callback_data
    elif url:
        button["url"] = url
    if style:
        button["style"] = style
    return button


async def _post(method: str, payload: dict):
    """Returns the Bot API response dict on success (truthy, ok=True), or None on failure (falsy).
    Kept truthy/falsy-compatible with existing `if not sent:` / `if not ok:` call sites."""
    url = f"{API_BASE}/{method}"
    try:
        async with aiohttp.ClientSession() as session:
            async with session.post(url, json=payload, timeout=aiohttp.ClientTimeout(total=10)) as resp:
                data = await resp.json()
                return data if data.get("ok") else None
    except Exception:
        return None


async def send_styled_photo(chat_id: int, photo: str, caption: str, keyboard: list, message_effect_id=None):
    """Returns the sent message's API response dict (so callers can read result['message_id']), or None on failure."""
    payload = {
        "chat_id": chat_id,
        "photo": photo,
        "caption": caption,
        "parse_mode": "HTML",
        "reply_markup": {"inline_keyboard": keyboard},
    }
    if message_effect_id:
        payload["message_effect_id"] = str(message_effect_id)
    return await _post("sendPhoto", payload)


async def send_styled_message(chat_id: int, text: str, keyboard: list, message_effect_id=None):
    """Returns the sent message's API response dict (so callers can read result['message_id']), or None on failure."""
    payload = {
        "chat_id": chat_id,
        "text": text,
        "parse_mode": "HTML",
        "link_preview_options": {"is_disabled": True},
        "reply_markup": {"inline_keyboard": keyboard},
    }
    if message_effect_id:
        payload["message_effect_id"] = str(message_effect_id)
    return await _post("sendMessage", payload)


async def edit_styled_media(chat_id: int, message_id: int, photo: str, caption: str, keyboard: list) -> bool:
    payload = {
        "chat_id": chat_id,
        "message_id": message_id,
        "media": {
            "type": "photo",
            "media": photo,
            "caption": caption,
            "parse_mode": "HTML",
        },
        "reply_markup": {"inline_keyboard": keyboard},
    }
    return await _post("editMessageMedia", payload)


async def edit_styled_caption(chat_id: int, message_id: int, caption: str, keyboard: list) -> bool:
    payload = {
        "chat_id": chat_id,
        "message_id": message_id,
        "caption": caption,
        "parse_mode": "HTML",
        "reply_markup": {"inline_keyboard": keyboard},
    }
    return await _post("editMessageCaption", payload)


async def edit_styled_text(chat_id: int, message_id: int, text: str, keyboard: list) -> bool:
    payload = {
        "chat_id": chat_id,
        "message_id": message_id,
        "text": text,
        "parse_mode": "HTML",
        "link_preview_options": {"is_disabled": True},
        "reply_markup": {"inline_keyboard": keyboard},
    }
    return await _post("editMessageText", payload)
