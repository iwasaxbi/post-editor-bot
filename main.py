import asyncio
from bot import Bot, web_app
from pyrogram import compose
from pyrogram.errors import FloodWait
from config import *
from helper.database import MongoDB

logger = LOGGER(__name__, "Main")

if "AUTO_DEL" not in globals():
    AUTO_DEL = 300


async def main():
    app = []

    try:
        logger.info("Connecting to MongoDB to sync custom photos/messages...")
        db = MongoDB(DB_URI, DB_NAME)
        await db.load_and_sync_messages(MESSAGES)
    except Exception as e:
        logger.error(f"MongoDB sync error on startup: {e}. Defaulting to config values.")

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
            DISABLE_BTN,
        )
    )

    max_retries = 5
    attempt = 0

    while attempt < max_retries:
        try:
            logger.info("Starting Bot Components...")
            logger.info(f"COMPOSE ATTEMPT NUMBER: {attempt + 1}")
            await compose(app)
            break

        except FloodWait as e:
            wait_time = e.value + 10
            logger.warning(
                f"FloodWait: waiting {wait_time}s (Attempt {attempt + 1}/{max_retries})"
            )
            await asyncio.sleep(wait_time)
            attempt += 1

        except Exception as e:
            logger.error(f"Bot crashed: {e}")
            attempt += 1
            if attempt < max_retries:
                wait = 30 * attempt
                logger.info(f"Retrying in {wait}s...")
                await asyncio.sleep(wait)
            else:
                logger.critical("Max retries reached. Stopping bot.")
                raise


async def runner():
    logger.info("Binding WebApp server before bot initialization...")
    await web_app()
    logger.info(f"WebApp server bound on port {PORT}.")

    try:
        await main()
    except Exception as e:
        logger.critical(f"Critical error in main: {e}")
        raise


if __name__ == "__main__":
    try:
        asyncio.run(runner())
    except KeyboardInterrupt:
        logger.info("Bot stopped by user.")
    except Exception as e:
        logger.critical(f"Fatal error: {e}")