import asyncio
import uuid
from pyrogram import filters, Client
from pyrogram.types import Message, InlineKeyboardMarkup, InlineKeyboardButton
from pyrogram.errors import FloodWait
from helper.helper_func import encode

#===============================================================#

@Client.on_message(filters.private & filters.incoming & ~filters.command(['start', 'shortner','users','broadcast','batch','genlink','stats', 'pbroadcast', 'db', 'adddb', 'add_db', 'removedb', 'rm_db', 'ban', 'unban', 'addpremium', 'delpremium', 'premiumusers', 'request', 'profile', 'plans', 'setqr', 'cleanupusers', 'custom_batch', 'done', 'retrybroadcast', 'nbatch']))
async def channel_post(client: Client, message: Message):
    if not message.from_user or message.from_user.id not in client.admins:
        return await message.reply(client.reply_text or "ɪ ᴅᴏɴ'ᴛ ᴜɴᴅᴇʀsᴛᴀɴᴅ ᴛʜɪs. ᴜsᴇ /start ᴛᴏ ʙᴇɢɪɴ.")
        
    reply_text = await message.reply_text("Please Wait...!", quote = True)
    try:
        post_message = await message.copy(chat_id = client.db, disable_notification=True)
    except FloodWait as e:
        await asyncio.sleep(e.value)
        post_message = await message.copy(chat_id = client.db, disable_notification=True)
    except Exception as e:
        print(e)
        await reply_text.edit_text("Something went Wrong..!")
        return
        
    converted_id = post_message.id * abs(client.db)
    string = f"get-{converted_id}"
    base64_string = await encode(string)
    link = f"https://t.me/{client.username}?start={base64_string}"

    buttons = [[InlineKeyboardButton("🔁 Share URL", url=f'https://telegram.me/share/url?url={link}')]]
    reply_markup = InlineKeyboardMarkup(buttons)

    await reply_text.edit(f"<b>Here is your link</b>\n\n{link}", reply_markup=reply_markup, disable_web_page_preview = True)

    if not client.disable_btn:
        await post_message.edit_reply_markup(reply_markup)

#===============================================================#

@Client.on_message(filters.channel & filters.incoming)
async def new_post(client: Client, message: Message):
    if message.chat.id != client.db:
        return
    if client.disable_btn:
        return

    converted_id = message.id * abs(client.db)
    string = f"get-{converted_id}"
    base64_string = await encode(string)
    link = f"https://t.me/{client.username}?start={base64_string}"
    
    buttons = [[InlineKeyboardButton("Share URL", url=f'https://telegram.me/share/url?url={link}')]]
    reply_markup = InlineKeyboardMarkup(buttons)
    try:
        await message.edit_reply_markup(reply_markup)
    except Exception as e:
        print(e)
        pass

_custom_batch_state = {}

@Client.on_message(filters.private & filters.command(["custom_batch"]))
async def custom_batch_start(client: Client, message: Message):
    if message.from_user.id not in client.admins:
        return
    _custom_batch_state[message.from_user.id] = []
    await message.reply_text(
        "🟢 Custom batch mode ON.\nAb messages bhejo (forward ya normal, kisi bhi source se).\nKhatam hone par /done bhejo."
    )

@Client.on_message(filters.private & filters.command(["done"]))
async def custom_batch_done(client: Client, message: Message):
    if message.from_user.id not in client.admins:
        return
    pairs = _custom_batch_state.pop(message.from_user.id, None)
    if pairs is None:
        return await message.reply_text("❌ Koi custom_batch active nahi hai.")
    if not pairs:
        return await message.reply_text("❌ Koi message add nahi kiya gaya.")

    # ✅ FIX: Poori ID list ko link mein encode karne se payload 64-char
    # Telegram limit se bahar chala jata tha (isliye link click karne par
    # kuch hota hi nahi tha — Telegram silently drop kar deta tha).
    # Ab sirf ek chhota batch_id link mein jaata hai, poori list (order
    # exactly waisa hi jaisa collect hua) DB mein store hoti hai.
    # ✅ FIX: pehle copied.id (client.db mein copy hone ka order) se sort
    # karte the, jo concurrent/async processing ki wajah se admin ke asli
    # bhejne ke order se match nahi karta tha. Ab original message.id
    # (jis order mein admin ne bheja) ke hisaab se sort karte hain, phir
    # sirf copied ids nikalte hain — is se serial order guaranteed rehta hai.
    ids = [copied_id for _, copied_id in sorted(pairs)]

    batch_id = str(uuid.uuid4())[:8]
    db = getattr(client, "mongodb", None)
    if db:
        await db.save_recent_batch(batch_id, {
            "channel_id": client.db,
            "message_ids": ids,
        })

    string = f"cbatch2-{batch_id}"
    base64_string = await encode(string)
    link = f"https://t.me/{client.username}?start={base64_string}"

    await message.reply_text(f"<b>Custom batch ready ✅</b>\n\n{link}", disable_web_page_preview=True)

# ✅ FIX 1: group=5 → group=-200 taaki ye collector baaki private-message
#    handlers chalne se PEHLE hi chal jaaye aur stop_propagation() kar de —
#    isse "link + collector" dono ek saath chalne wala bug fix ho gaya.
# ✅ FIX 2: FloodWait.x → FloodWait.value (Pyrogram 2.x mein .x attribute
#    exist nahi karta, isse AttributeError crash ho raha tha).
@Client.on_message(filters.private & filters.incoming & ~filters.command(["custom_batch", "done", "start"]), group=-200)
async def custom_batch_collector(client: Client, message: Message):
    if message.from_user.id not in client.admins:
        return
    if message.from_user.id not in _custom_batch_state:
        return  # state active nahi hai, ignore — normal flow chalega

    # ✅ SAFETY: agar ye kisi bhi command jaisa text hai, collect mat karo
    # (isse purana bug fix hua jahan '/done' khud hi ek batch item ban jata tha)
    if message.text and message.text.strip().startswith("/"):
        return

    try:
        copied = await message.copy(chat_id=client.db, disable_notification=True)
    except FloodWait as e:
        await asyncio.sleep(e.value)
        copied = await message.copy(chat_id=client.db, disable_notification=True)
    except Exception as e:
        print(e)
        return await message.reply_text("❌ Message store karne mein error aaya.")

    _custom_batch_state[message.from_user.id].append((message.id, copied.id))
    await message.reply_text(f"✅ Added ({len(_custom_batch_state[message.from_user.id])} total). /done jab khatam ho.")
    message.stop_propagation()