import asyncio
from bot import Bot, web_app
from pyrogram import compose
from pyrogram.errors import FloodWait
from keep_alive import keep_alive
from config import *
import logging
from helper.database import MongoDB  # Added for MongoDB mapping

# Logger setup
logger = LOGGER(__name__, "Main")

# Safe fallback
if 'AUTO_DEL' not in globals():
    AUTO_DEL = 300

# ✅ FIX 1: FloodWait handle karne ke liye retry logic
async def main():
    app = []

    # 🔥 NEW: Bot instance start hone se pehle database se custom photos/messages load karna
    try:
        logger.info("Connecting to MongoDB to sync custom photos/messages...")
        db = MongoDB(DB_URI, DB_NAME)
        await db.load_and_sync_messages(MESSAGES)
    except Exception as e:
        logger.error(f"⚠️ MongoDB sync error on startup: {e}. Defaulting to config values.")

    logger.info("Initializing Bot Instance...")
    app.append(
        Bot(
            SESSION,
            WORKERS,
            DB_CHANNEL,
            FSUBS,
            TOKEN,
            ADMINS,
            MESSAGES,
            AUTO_DEL,
            DB_URI,
            DB_NAME,
            API_ID,
            API_HASH,
            PROTECT,
            DISABLE_BTN
        )
    )

    # ✅ FIX 2: Retry loop with FloodWait handling
    max_retries = 5
    attempt = 0

    while attempt < max_retries:
        try:
            logger.info("Starting Bot Components...")
            logger.info(f"🔁 COMPOSE ATTEMPT NUMBER: {attempt + 1}")
            await compose(app)
            break  # Success - loop se bahar

        except FloodWait as e:
            wait_time = e.value + 10  # Buffer add karo
            logger.warning(
                f"⚠️ FloodWait! Telegram ne {wait_time} seconds wait maanga. "
                f"Attempt {attempt + 1}/{max_retries}"
            )
            await asyncio.sleep(wait_time)
            attempt += 1

        except Exception as e:
            logger.error(f"❌ Bot crashed: {e}")
            attempt += 1
            if attempt < max_retries:
                wait = 30 * attempt  # Exponential backoff: 30s, 60s, 90s...
                logger.info(f"🔁 {wait} seconds baad retry karunga...")
                await asyncio.sleep(wait)
            else:
                logger.critical("❌ Max retries reached. Bot band ho raha hai.")
                raise

# ✅ FIX 3: web_app alag task mein chalao - crash hone par dono band na hon
async def runner():
    logger.info("🔥 Starting Bot and WebApp Server...")

    # 🟢 ADDED BY GEMINI: Starts the Flask Web Server on Port 7860 to keep HF Space Alive 24/7
    try:
        logger.info("Starting 24/7 Keep-Alive Web Server...")
        keep_alive()
    except Exception as e:
        logger.error(f"⚠️ Error starting Keep-Alive Server: {e}")

    # web_app ko background task bana do
    web_task = asyncio.create_task(web_app())

    try:
        await main()
    except Exception as e:
        logger.critical(f"🚨 Critical error in main: {e}")
    finally:
        # web_app ko bhi gracefully band karo
        if not web_task.done():
            web_task.cancel()
            try:
                await web_task
            except asyncio.CancelledError:
                logger.info("WebApp server stopped.")

if __name__ == "__main__":
    try:
        asyncio.run(runner())
    except KeyboardInterrupt:
        logger.info("✅ Bot stopped by user.")
    except Exception as e:
        logger.critical(f"💀 Fatal error: {e}")