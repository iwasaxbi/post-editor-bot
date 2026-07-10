import os
import logging
from logging.handlers import RotatingFileHandler

# Bot Configuration
LOG_FILE_NAME = "bot.log"
PORT = int(os.environ.get("PORT", "7860"))
OWNER_ID = int(os.environ.get("OWNER_ID", "0"))
MSG_EFFECT = 5046509860389126442
SHORT_URL = os.environ.get("SHORT_URL", "linkshortify.com")
SHORT_API = os.environ.get("SHORT_API", "")
SHORT_TUT = os.environ.get("SHORT_TUT", "https://t.me/How_to_Download_7x/26")

# Bot Credentials (NEVER hardcode these — set them in HF Space Settings -> Variables and Secrets)
SESSION = os.environ.get("SESSION", "axbi_store")
TOKEN = os.environ.get("BOT_TOKEN")
API_ID = int(os.environ.get("API_ID", "0"))
API_HASH = os.environ.get("API_HASH")
WORKERS = int(os.environ.get("WORKERS", "5"))

# Fail fast if secrets are missing, instead of silently running with None
if not TOKEN:
    raise ValueError("BOT_TOKEN environment variable is not set. Add it in HF Space Secrets.")
if not API_HASH:
    raise ValueError("API_HASH environment variable is not set. Add it in HF Space Secrets.")
if not API_ID:
    raise ValueError("API_ID environment variable is not set. Add it in HF Space Secrets.")

# Database Configuration
DB_URI = os.environ.get("DATABASE_URI")
DB_NAME = os.environ.get("DB_NAME", "axbi_db")

if not DB_URI:
    raise ValueError("DATABASE_URI environment variable is not set. Add it in HF Space Secrets.")

# Force Subscription Channels
FSUBS = []

# Database Channel (Primary)
DB_CHANNEL = int(os.environ.get("DB_CHANNEL", "-1004381713506"))

# Admin IDs
ADMINS = [OWNER_ID] if OWNER_ID else []

# Bot Settings
DISABLE_BTN = True
PROTECT = True

# Messages Configuration
MESSAGES = {
    "START": "<b>›› ʜᴇʏ!!, {first} ~\n\nɪ ᴀᴍ ᴀ ᴘᴏᴡᴇʀꜰᴜʟ ꜰɪʟᴇ sᴛᴏʀᴇ ʙᴏᴛ. ɪ ᴄᴀɴ sᴛᴏʀᴇ ꜰɪʟᴇs ɪɴ ᴘʀɪᴠᴀᴛᴇ ᴄʜᴀɴɴᴇʟs ᴀɴᴅ sʜᴀʀᴇ ᴛʜᴇᴍ ᴡɪᴛʜ ᴜsᴇʀs ᴠɪᴀ ʟɪɴᴋs.</b>",
    "FSUB": "<blockquote>✦ ʏᴏᴜʀ ꜰɪʟᴇ ɪs ʀᴇᴀᴅʏ</blockquote>\n\nᴊᴏɪɴ ᴛʜᴇ ᴄʜᴀɴɴᴇʟs ʙᴇʟᴏᴡ ᴛᴏ ᴜɴʟᴏᴄᴋ ʏᴏᴜʀ ꜰɪʟᴇ.",
    "ABOUT": "<b>›› ᴍʏ ɴᴀᴍᴇ: ᴀxʙɪ ꜰɪʟᴇ sᴛᴏʀᴇ ʙᴏᴛ\n›› ʟᴀɴɢᴜᴀɢᴇ: <a href='https://docs.python.org/3/'>Pʏᴛʜᴏɴ 3</a> \n›› ʟɪʙʀᴀʀʏ: <a href='https://docs.pyrogram.org/'>Pʏʀᴏɢʀᴀᴍ ᴠ2</a> \n›› ᴅᴀᴛᴀʙᴀsᴇ: <a href='https://www.mongodb.com/docs/'>Mᴏɴɢᴏ ᴅʙ</a></b>",
    "REPLY": "<b>Join Our Channel For Updates</b>",
    "SHORT_MSG": "<b>📊 ʜᴇʏ {first}, \n\n‼️ ɢᴇᴛ ᴀʟʟ ꜰɪʟᴇꜱ ɪɴ ᴀ ꜱɪɴɢʟᴇ ʟɪɴᴋ ‼️\n\n ⌯ ʏᴏᴜʀ ʟɪɴᴋ ɪꜱ ʀᴇᴀᴅʏ, ᴋɪɴᴅʟʏ ᴄʟɪᴄᴋ ᴏɴ ᴏᴘᴇɴ ʟɪɴᴋ ʙᴜᴛᴛᴏɴ..</b>",
    "START_PHOTO": "https://graph.org/file/510affa3d4b6c911c12e3.jpg",
    "FSUB_PHOTO": "https://telegra.ph/file/7a16ef7abae23bd238c82-b8fbdcb05422d71974.jpg",
    "SHORT_PIC": "https://telegra.ph/file/7a16ef7abae23bd238c82-b8fbdcb05422d71974.jpg",
    "SHORT": "https://telegra.ph/file/8aaf4df8c138c6685dcee-05d3b183d4978ec347.jpg"
}

def LOGGER(name: str, client_name: str) -> logging.Logger:
    logger = logging.getLogger(name)
    if not logger.handlers:
        formatter = logging.Formatter(
            f"[%(asctime)s - %(levelname)s] - {client_name} - %(name)s - %(message)s",
            datefmt='%d-%b-%y %H:%M:%S'
        )
        file_handler = RotatingFileHandler(LOG_FILE_NAME, maxBytes=50_000_000, backupCount=10)
        file_handler.setFormatter(formatter)
        stream_handler = logging.StreamHandler()
        stream_handler.setFormatter(formatter)
        logger.setLevel(logging.INFO)
        logger.addHandler(file_handler)
        logger.addHandler(stream_handler)
    return logger