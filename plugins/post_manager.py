import asyncio
from pyrogram import Client, filters
from pyrogram.types import InlineKeyboardButton, InlineKeyboardMarkup
from aiohttp import web
import database 
import config
import random

class Bot(Client):
    def __init__(self):
        super().__init__(
            "rei_posting_bot",
            api_id=config.API_ID,
            api_hash=config.API_HASH,
            bot_token=config.BOT_TOKEN,
            plugins={"root": "plugins"}
        )

    async def start(self):
        await super().start()
        print("🚀 REI Bot Started Successfully!")

        # ✅ FIX: Anti-Peer-ID-Invalid Warmup (Force Interaction)
        try:
            print(f"🔍 Warming up storage channel: {config.STORAGE_CHANNEL_ID}")
            # Try to send a silent action or message to force-resolve
            await self.send_message(chat_id=config.STORAGE_CHANNEL_ID, text="🔄 REI Bot initializing connection...")
            print("✅ Storage channel successfully connected and cached!")
        except Exception as e:
            print(f"⚠️ Warmup Warning: {e} (Bot will try to recover during next upload)")

    async def stop(self, *args):
        await super().stop()
        print("🛑 REI Bot Stopped.")

# Initialize the Bot instance for main.py to import
bot = Bot()

# --- ADMIN START HANDLER ---
@bot.on_message(filters.command("start") & filters.private)
async def start_handler(client, message):
    if message.from_user.id == config.ADMIN_ID:
        buttons = InlineKeyboardMarkup([
            [InlineKeyboardButton("🖼️ RANDOM PHOTO POOL", callback_data="pool_menu")],
            [InlineKeyboardButton("📢 CONTROL ROOM", url=config.CONTROL_ROOM_LINK)]
        ])
    else:
        buttons = None
    
    photos = await database.get_all_photos("start")
    text = "✦ ʜᴇʏ ⭔{}⭔!!🖇️💕 — ᴡᴇʟᴄᴏᴍᴇ ᴛᴏ ʀᴇɪ ᴘᴏsᴛɪɴɢ ᴇɴɢɪɴᴇ. ❞".format(message.from_user.first_name)
    
    if photos:
        random_pic = random.choice(photos)
        await message.reply_photo(photo=random_pic, caption=text, reply_markup=buttons)
    else:
        await message.reply(text, reply_markup=buttons)

# --- ADMIN PANEL CALLBACKS ---
@bot.on_callback_query()
async def callback_handler(client, query):
    if query.data == "pool_menu":
        await query.message.edit_text("🎲 **SELECT POOL TO MANAGE**", reply_markup=InlineKeyboardMarkup([
            [InlineKeyboardButton("START PAGE (1)", callback_data="manage_start")],
            [InlineKeyboardButton("🔙 BACK", callback_data="back_main")]
        ]))

    elif query.data == "manage_start":
        photos = await database.get_all_photos("start")
        await query.message.edit_text(f"🖼️ **START POOL**\n\nTotal: {len(photos)}\n\nSend a photo to ADD it.", 
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("🗑️ CLEAR ALL", callback_data="clear_start")],
                [InlineKeyboardButton("🔙 BACK", callback_data="pool_menu")]
            ]))

    elif query.data == "clear_start":
        await database.clear_pool("start")
        await query.answer("Pool Cleared!", show_alert=True)
        await query.message.edit_text("Pool Cleared.", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 BACK", callback_data="pool_menu")]]))

# --- PHOTO CAPTURE LOGIC ---
@bot.on_message(filters.photo & filters.private)
async def photo_handler(client, message):
    await database.add_photo("start", message.photo.file_id)
    await message.reply("✅ Photo added to Start Pool!")

# --- WEB SERVER FOR HUGGING FACE SPACES ---
async def handle(request):
    return web.Response(text="REI Bot is alive and running! 🌸")

async def web_app():
    app = web.Application()
    app.router.add_get("/", handle)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "0.0.0.0", 7860)
    await site.start()
    print("🌐 WebApp server started on port 7860")
    while True:
        await asyncio.sleep(3600)