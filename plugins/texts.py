from pyrogram import Client, filters
from pyrogram.types import CallbackQuery, Message, InlineKeyboardButton, InlineKeyboardMarkup

#===============================================================#

async def texts(client, query):
    msg = f"""<blockquote>**Text Configuration:**</blockquote>
**Start Message:**
<pre>{client.messages.get('START', 'Empty')}</pre>
**Force Sub Message:**
<pre>{client.messages.get('FSUB', 'Empty')}</pre>
**About Message:**
<pre>{client.messages.get('ABOUT', 'Empty')}</pre>
**Reply Message:**
<pre>{client.reply_text}</pre>
    """
    reply_markup = InlineKeyboardMarkup([
        [InlineKeyboardButton(f'ꜱᴛᴀʀᴛ ᴛᴇxᴛ', 'start_txt'), InlineKeyboardButton(f'ꜰꜱᴜʙ ᴛᴇxᴛ', 'fsub_txt')],
        [InlineKeyboardButton('ʀᴇᴘʟʏ ᴛᴇxᴛ', 'reply_txt'), InlineKeyboardButton('ᴀʙᴏᴜᴛ ᴛᴇxᴛ', 'about_txt')],
        [InlineKeyboardButton('◂ ʙᴀᴄᴋ', 'settings')]]
    )
    await query.message.edit_text(msg, reply_markup=reply_markup)
    return

#===============================================================#

@Client.on_callback_query(filters.regex("^start_txt$"))
async def start_txt(client: Client, query: CallbackQuery):
    await query.answer()
    ask_text = await client.ask(query.from_user.id, "Send new start text message in the next 60 seconds, send `0` to cancel or wait 60 seconds!\n\n__Note you can use both markdown and html formatting!__", filters=filters.text, timeout=60)
    try:
        text = ask_text.text
        if text == '0':
            return await ask_text.reply("__Start text has not changed!__")
        client.messages['START'] = text
        # FIX (persistence): previously only set in client.messages (RAM).
        # On bot restart, bot.py's load_and_sync_messages() reloads from
        # MongoDB and this change would be lost. Now also saved to DB.
        try:
            await client.mongodb.update_message_setting('START', text)
        except Exception as db_err:
            client.LOGGER(__name__, client.name).warning(f"Failed to persist START text to database: {db_err}")
        # FIX (MESSAGE_NOT_MODIFIED): the settings panel refresh is only a
        # cosmetic re-render (it just shows ✓ set / ✗ not set, not the
        # actual text), so if the panel's content doesn't change Telegram
        # raises MESSAGE_NOT_MODIFIED here. That exception used to be
        # caught by the outer try/except, which swallowed it silently but
        # also skipped the "text has been changed!" confirmation reply
        # below (since it never got there). Wrapping just this refresh
        # call means a failed panel refresh can no longer block the
        # confirmation message from being sent.
        try:
            await texts(client, query)
        except Exception as refresh_err:
            client.LOGGER(__name__, client.name).warning(f"start_txt panel refresh error: {refresh_err}")
        return await ask_text.reply("__Start text has been changed!__")
    except Exception as e:
       client.LOGGER(__name__, client.name).warning(f"start_txt error: {e}")

#===============================================================#

@Client.on_callback_query(filters.regex("^fsub_txt$"))
async def force_txt(client: Client, query: CallbackQuery):
    await query.answer()
    ask_text = await client.ask(query.from_user.id, "Send new force sub text message in the next 60 seconds, send `0` to cancel or wait 60 seconds!\n\n__Note you can use both markdown and html formatting!__", filters=filters.text, timeout=60)
    try:
        text = ask_text.text
        if text == '0':
            return await ask_text.reply("__Force Sub text has not changed!__")
        client.messages['FSUB'] = text
        # FIX (persistence): same as start_txt — now also saved to
        # MongoDB so it survives a restart.
        try:
            await client.mongodb.update_message_setting('FSUB', text)
        except Exception as db_err:
            client.LOGGER(__name__, client.name).warning(f"Failed to persist FSUB text to database: {db_err}")
        # FIX (MESSAGE_NOT_MODIFIED): see start_txt above for the full
        # explanation. Isolating this call stops a no-op panel refresh
        # from ever blocking the confirmation reply.
        try:
            await texts(client, query)
        except Exception as refresh_err:
            client.LOGGER(__name__, client.name).warning(f"force_txt panel refresh error: {refresh_err}")
        return await ask_text.reply("__Force Sub text has been changed!__")
    except Exception as e:
       client.LOGGER(__name__, client.name).warning(f"force_txt error: {e}")

#===============================================================#

@Client.on_callback_query(filters.regex("^about_txt$"))
async def about_txt(client: Client, query: CallbackQuery):
    await query.answer()
    ask_text = await client.ask(query.from_user.id, "Send new about text message in the next 60 seconds, send `0` to cancel or wait 60 seconds!\n\n__Note you can use both markdown and html formatting!__", filters=filters.text, timeout=60)
    try:
        text = ask_text.text
        if text == '0':
            return await ask_text.reply("__About text has not changed!__")
        client.messages['ABOUT'] = text
        # FIX (persistence): same as start_txt — now also saved to
        # MongoDB so it survives a restart.
        try:
            await client.mongodb.update_message_setting('ABOUT', text)
        except Exception as db_err:
            client.LOGGER(__name__, client.name).warning(f"Failed to persist ABOUT text to database: {db_err}")
        # FIX (MESSAGE_NOT_MODIFIED): see start_txt above for the full
        # explanation. Isolating this call stops a no-op panel refresh
        # from ever blocking the confirmation reply.
        try:
            await texts(client, query)
        except Exception as refresh_err:
            client.LOGGER(__name__, client.name).warning(f"about_txt panel refresh error: {refresh_err}")
        return await ask_text.reply("__About text has been changed!__")
    except Exception as e:
       client.LOGGER(__name__, client.name).warning(f"about_txt error: {e}")
#===============================================================#

@Client.on_callback_query(filters.regex("^reply_txt$"))
async def reply_txt(client: Client, query: CallbackQuery):
    await query.answer()
    ask_text = await client.ask(query.from_user.id, "Send new reply text message in the next 60 seconds, send `0` to cancel or wait 60 seconds!\n\n__Note you can use both markdown and html formatting!__", filters=filters.text, timeout=60)
    try:
        text = ask_text.text
        if text == '0':
            return await ask_text.reply("__Reply text has not changed!__")
        client.reply_text = text
        # FIX (persistence): client.reply_text is set from
        # MESSAGES['REPLY'] at startup (see bot.py __init__), so it needs
        # to be saved under the same 'REPLY' key for load_and_sync_messages()
        # to correctly restore it on the next restart. Previously this was
        # RAM-only and reverted on every restart.
        try:
            await client.mongodb.update_message_setting('REPLY', text)
        except Exception as db_err:
            client.LOGGER(__name__, client.name).warning(f"Failed to persist REPLY text to database: {db_err}")
        # FIX (MESSAGE_NOT_MODIFIED): see start_txt above for the full
        # explanation. Isolating this call stops a no-op panel refresh
        # from ever blocking the confirmation reply.
        try:
            await texts(client, query)
        except Exception as refresh_err:
            client.LOGGER(__name__, client.name).warning(f"reply_txt panel refresh error: {refresh_err}")
        return await ask_text.reply("__Reply text has been changed!__")
    except Exception as e:
       client.LOGGER(__name__, client.name).warning(f"reply_txt error: {e}")