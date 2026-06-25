import asyncio
from bot import Bot, web_app
from pyrogram import compose
from config import *
import logging

# Logger setup
logger = LOGGER(__name__, "Main")

# Safe fallback
if 'AUTO_DEL' not in globals(): AUTO_DEL = 300

async def main():
    app = []
    
    # Create bot instance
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
    
    logger.info("Starting Bot Components...")
    await compose(app)

async def runner():
    # Humein keep_alive() (Flask thread) ki alag se zaroorat nahi hai 
    # agar tumhara web_app() function already Hugging Face ka port use kar raha hai.
    
    logger.info("🔥 Starting Bot and WebApp Server...")
    
    try:
        # Dono ko ek saath chalao
        await asyncio.gather(
            main(),
            web_app()
        )
    except Exception as e:
        logger.error(f"Critical error in runner: {e}")

if __name__ == "__main__":
    try:
        asyncio.run(runner())
    except KeyboardInterrupt:
        logger.info("Bot stopped by user.")
        