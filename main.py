import asyncio
from bot import Bot, web_app
from pyrogram import compose
from config import *

# Safe fallback if missing in config
if 'AUTO_DEL' not in globals(): AUTO_DEL = 300

async def main():
    app = []

    # Create bot instance using config.py values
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

    await compose(app)


async def runner():
    await asyncio.gather(
        main(),
        web_app()
    )
    # Bot ko server par 24/7 active rakhne ke liye loop
    while True:
        await asyncio.sleep(3600)

asyncio.run(runner())