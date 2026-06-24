import asyncio
from bot import Bot, web_app
from pyrogram import compose
from config import *
from flask import Flask
from threading import Thread

# Safe fallback if missing in config
if 'AUTO_DEL' not in globals(): AUTO_DEL = 300

# --- HUGGING FACE ALIVE HACK START ---
# Ek extra lightweight server jo Hugging Face ke port 7860 ko hamesha khula rakhega
ping_app = Flask('')

@ping_app.route('/')
def home():
    return "AXBI Bot is 100% Alive and Kicking! 🚀"

def run_ping_server():
    try:
        # Hugging Face default port 7860 hi read karta hai
        ping_app.run(host='0.0.0.0', port=7860)
    except Exception as e:
        print(f"Ping server error: {e}")

def keep_alive():
    t = Thread(target=run_ping_server)
    t.daemon = True
    t.start()
# --- HUGGING FACE ALIVE HACK END ---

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
    # Bot aur inbuilt webapp chalne se pehle hum apna alive handler start karenge
    keep_alive()
    print("🔥 Hugging Face 24/7 Keep-Alive Server Started!")

    # Yeh dono cheezein (Bot aur pehle se bina hua Web App) ek saath chalengi
    await asyncio.gather(
        main(),
        web_app()
    )

if __name__ == "__main__":
    asyncio.run(runner())