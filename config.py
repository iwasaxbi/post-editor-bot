import os
import logging
from logging.handlers import RotatingFileHandler

# Core Server & Bot Settings
LOG_FILE_NAME = "bot.log"
PORT = int(os.environ.get("PORT", "8080"))
OWNER_ID = int(os.environ.get("OWNER_ID", "0"))
SESSION = os.environ.get("SESSION", "axbi_post_editor")
WORKERS = int(os.environ.get("WORKERS", "5"))

# Required Credentials (Set in Render Environment Variables)
TOKEN = os.environ.get("BOT_TOKEN")
API_ID = int(os.environ.get("API_ID", "0"))
API_HASH = os.environ.get("API_HASH")
DB_URI = os.environ.get("DATABASE_URI")
DB_NAME = os.environ.get("DB_NAME", "axbi_post_editor")

if not TOKEN:
    raise ValueError("BOT_TOKEN environment variable is not set.")
if not API_HASH:
    raise ValueError("API_HASH environment variable is not set.")
if not API_ID:
    raise ValueError("API_ID environment variable is not set.")
if not DB_URI:
    raise ValueError("DATABASE_URI environment variable is not set.")

# Force Subscription & Admins
FSUBS = []
ADMINS = [OWNER_ID] if OWNER_ID else []

# Compatibility Defaults (Optional — not needed on Render)
DB_CHANNEL = int(os.environ.get("DB_CHANNEL", "0"))
MSG_EFFECT = 5046509860389126442
SHORT_URL = os.environ.get("SHORT_URL", "")
SHORT_API = os.environ.get("SHORT_API", "")
SHORT_TUT = os.environ.get("SHORT_TUT", "")
DISABLE_BTN = False
PROTECT = False

# Messages Configuration (Monochrome Theme)
MESSAGES = {
    "START": (
        "<b>›› ʜᴇʏ {first}</b>\n\n"
        "<blockquote>◈ ᴇᴅɪᴛ ᴀɴʏ ᴄʜᴀɴɴᴇʟ ᴘᴏsᴛ — ᴛᴇxᴛ, ᴄᴀᴘᴛɪᴏɴ, ʙᴀɴɴᴇʀ & ɪɴʟɪɴᴇ ʙᴜᴛᴛᴏɴs.\n"
        "› sᴇɴᴅ /edit ᴛᴏ ɢᴇᴛ sᴛᴀʀᴛᴇᴅ.</blockquote>"
    ),
    "FSUB": (
        "<blockquote>✦ ᴀᴄᴄᴇss ʟᴏᴄᴋᴇᴅ</blockquote>\n\n"
        "› ᴊᴏɪɴ ᴛʜᴇ ᴄʜᴀɴɴᴇʟs ʙᴇʟᴏᴡ ᴛᴏ ᴜsᴇ ᴛʜᴇ ᴘᴏsᴛ ᴇᴅɪᴛᴏʀ."
    ),
    "ABOUT": (
        "<b>›› ɴᴀᴍᴇ :</b> ᴀxʙɪ ᴘᴏsᴛ ᴇᴅɪᴛᴏʀ ʙᴏᴛ\n"
        "<b>›› ʟᴀɴɢᴜᴀɢᴇ :</b> <a href='https://docs.python.org/3/'>ᴘʏᴛʜᴏɴ 3</a>\n"
        "<b>›› ʟɪʙʀᴀʀʏ :</b> <a href='https://docs.pyrogram.org/'>ᴘʏʀᴏɢʀᴀᴍ ᴠ2</a>\n"
        "<b>›› ᴅᴀᴛᴀʙᴀsᴇ :</b> <a href='https://www.mongodb.com/docs/'>ᴍᴏɴɢᴏᴅʙ</a>"
    ),
    "REPLY": "<b>› sᴇɴᴅ /edit ᴛᴏ ᴇᴅɪᴛ ᴀ ᴄʜᴀɴɴᴇʟ ᴘᴏsᴛ.</b>",
    "SHORT_MSG": "<b>› ᴄʟɪᴄᴋ ʙᴇʟᴏᴡ ᴛᴏ ᴄᴏɴᴛɪɴᴜᴇ.</b>",
    "START_PHOTO": "https://graph.org/file/510affa3d4b6c911c12e3.jpg",
    "FSUB_PHOTO": "https://telegra.ph/file/7a16ef7abae23bd238c82-b8fbdcb05422d71974.jpg",
    "SHORT_PIC": "https://telegra.ph/file/7a16ef7abae23bd238c82-b8fbdcb05422d71974.jpg",
    "SHORT": "https://telegra.ph/file/8aaf4df8c138c6685dcee-05d3b183d4978ec347.jpg",
}


def LOGGER(name: str, client_name: str) -> logging.Logger:
    logger = logging.getLogger(name)
    if not logger.handlers:
        formatter = logging.Formatter(
            f"[%(asctime)s - %(levelname)s] - {client_name} - %(name)s - %(message)s",
            datefmt="%d-%b-%y %H:%M:%S",
        )
        file_handler = RotatingFileHandler(LOG_FILE_NAME, maxBytes=50_000_000, backupCount=10)
        file_handler.setFormatter(formatter)
        stream_handler = logging.StreamHandler()
        stream_handler.setFormatter(formatter)
        logger.setLevel(logging.INFO)
        logger.addHandler(file_handler)
        logger.addHandler(stream_handler)
    return logger