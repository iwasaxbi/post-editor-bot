import asyncio
from aiohttp import web
from bot import Bot, web_app
from pyrogram import compose
from config import *

# Safe fallback if missing in config
if 'AUTO_DEL' not in globals(): AUTO_DEL = 300
if 'PORT' not in globals(): PORT = '5010'

# Dummy Web Server Handler to satisfy Hugging Face
async def hello(request):
    return web.Response(text="Bot is running successfully 24/7!")

async def start_web_server():
    app = web.Application()
    app.add_routes([web.get('/', hello)])
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, '0.0.0.0', int(PORT))
    await site.start()
    print(f"=== Web Server Started on Port {PORT} ===")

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

    # Start the web server first so Hugging Face gets a success signal immediately
    await start_web_server()
    await compose(app)

async def runner():
    await asyncio.gather(
        main(),
        web_app()
    )

asyncio.run(runner())