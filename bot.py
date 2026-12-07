

from aiohttp import web
from plugins import web_server

from pyrogram import Client
from pyrogram.enums import ParseMode
from pyrogram.types import BotCommand, BotCommandScopeDefault, BotCommandScopeChat
import sys
from datetime import datetime
from config import LOGGER, PORT, OWNER_ID, SHORT_URL, SHORT_API, SHORT_TUT
from helper import MongoDB

version = "v1.0.0"


class Bot(Client):
    def __init__(self, session, workers, db, fsub, token, admins, messages, auto_del, db_uri, db_name, api_id, api_hash, protect, disable_btn):
        super().__init__(
            name=session,
            api_hash=api_hash,
            api_id=api_id,
            plugins={
                "root": "plugins"
            },
            workers=workers,
            bot_token=token
        )
        self.LOGGER = LOGGER
        self.name = session
        self.db = db
        self.fsub = fsub
        self.owner = OWNER_ID
        self.fsub_dict = {}
        self.admins = admins + [OWNER_ID] if OWNER_ID not in admins else admins
        self.messages = messages
        self.auto_del = auto_del
        self.protect = protect
        self.req_fsub = {}
        self.disable_btn = disable_btn
        self.reply_text = messages.get('REPLY', 'Do not send any useless message in the bot.')
        self.mongodb = MongoDB(db_uri, db_name)
        self.req_channels = []
        self.db_channels = {}
        self.primary_db_channel = db
    
    async def start(self):
        import os
        self.LOGGER(__name__, self.name).info(f"🔍 PROCESS PID: {os.getpid()}")
        await super().start()
        usr_bot_me = await self.get_me()
        self.uptime = datetime.now()

        try:
            db_admins = await self.mongodb.get_admins_list()
            if db_admins:
                merged = list(set(db_admins + [self.owner]))
                self.admins = merged
                self.LOGGER(__name__, self.name).info(f"Loaded {len(self.admins)} admin(s) from database.")
            else:
                await self.mongodb.set_admins_list(self.admins)
                self.LOGGER(__name__, self.name).info("No admins found in database — seeded with config.py defaults.")
        except Exception as e:
            self.LOGGER(__name__, self.name).warning(f"Error loading admins from database: {e}")

        # FIX: return value ab self.messages ko assign ho rahi hai — pehle
        # yeh ignore ho rahi thi isliye DB mein saved FSUB text/photo
        # restart ke baad load hi nahi hote the.
        try:
            self.messages = await self.mongodb.load_and_sync_messages(self.messages)
        except Exception as e:
            self.LOGGER(__name__, self.name).warning(f"Error syncing messages from database: {e}")

        try:
            self.protect = await self.mongodb.get_bot_setting("protect", default=self.protect)
            self.auto_del = await self.mongodb.get_bot_setting("auto_del", default=self.auto_del)
            self.LOGGER(__name__, self.name).info(f"Loaded protect={self.protect}, auto_del={self.auto_del} from database.")
        except Exception as e:
            self.LOGGER(__name__, self.name).warning(f"Error loading protect/auto_del from database: {e}")

        if len(self.fsub) > 0:
            for channel in self.fsub:
                try:
                    chat = await self.get_chat(channel[0])
                    name = chat.title
                    link = None
                    if not channel[1]:
                        link = chat.invite_link
                    if not link and not channel[2]:
                        chat_link = await self.create_chat_invite_link(channel[0], creates_join_request=channel[1])
                        link = chat_link.invite_link
                    if not channel[1]:
                        self.fsub_dict[channel[0]] = [name, link, False, 0]
                    if channel[1]:
                        self.fsub_dict[channel[0]] = [name, link, True, 0]
                        self.req_channels.append(channel[0])
                    if channel[2] > 0:
                        self.fsub_dict[channel[0]] = [name, None, channel[1], channel[2]]
                except Exception as e:
                    self.LOGGER(__name__, self.name).warning("Bot can't Export Invite link from Force Sub Channel!")
                    self.LOGGER(__name__, self.name).warning("\nBot Stopped.")
                    sys.exit()
                    
        try:
            db_fsub_channels = await self.mongodb.get_fsub_channels()
            for channel_id_str, channel_data in db_fsub_channels.items():
                channel_id = int(channel_id_str)
                if channel_id in self.fsub_dict:
                    continue
                try:
                    chat = await self.get_chat(channel_id)
                    name = chat.title
                    channel_data[0] = name
                    self.fsub_dict[channel_id] = channel_data
                    if channel_data[2]:
                        self.req_channels.append(channel_id)
                except Exception as e:
                    self.LOGGER(__name__, self.name).warning(f"Could not load dynamic fsub channel {channel_id}: {e}")
                    await self.mongodb.remove_fsub_channel(channel_id)
        except Exception as e:
            self.LOGGER(__name__, self.name).warning(f"Error loading dynamic fsub channels: {e}")
            
        await self.mongodb.set_channels(self.req_channels)
        
        try:
            db_channels_data = await self.mongodb.get_db_channels()
            self.db_channels = {}
            self.primary_db_channel = self.db
            
            for channel_id_str, channel_data in db_channels_data.items():
                channel_id = int(channel_id_str)
                try:
                    chat = await self.get_chat(channel_id)
                    channel_data['name'] = chat.title
                    self.db_channels[channel_id_str] = channel_data
                    
                    if channel_data.get('is_primary', False):
                        self.primary_db_channel = channel_id
                        self.db = channel_id
                        
                except Exception as e:
                    self.LOGGER(__name__, self.name).warning(f"Could not load DB channel {channel_id}: {e}")
                    await self.mongodb.remove_db_channel(channel_id)
        except Exception as e:
            self.LOGGER(__name__, self.name).warning(f"Error loading DB channels: {e}")
        
        try:
            shortner_settings = await self.mongodb.get_shortner_settings()
            self.short_url = shortner_settings.get('short_url', SHORT_URL)
            self.short_api = shortner_settings.get('short_api', SHORT_API)
            self.tutorial_link = shortner_settings.get('tutorial_link', SHORT_TUT)
            self.shortner_enabled = shortner_settings.get('enabled', True)
        except Exception as e:
            self.LOGGER(__name__, self.name).warning(f"Error loading shortner settings: {e}")
            self.short_url = SHORT_URL
            self.short_api = SHORT_API
            self.tutorial_link = SHORT_TUT
            self.shortner_enabled = True
        
        try:
            db_channel = await self.get_chat(self.db)
            self.db_channel = db_channel
            test = await self.send_message(chat_id = db_channel.id, text = "Testing Message by @ProYato")
            await test.delete()
            
            self.LOGGER(__name__, self.name).info(f"Primary DB Channel: {self.primary_db_channel}")
            self.LOGGER(__name__, self.name).info(f"Total DB Channels: {len(self.db_channels)}")
        except Exception as e:
            self.LOGGER(__name__, self.name).warning(e)
            self.LOGGER(__name__, self.name).warning(f"Make Sure bot is Admin in DB Channel, and Double check the database channel Value, Current Value {self.db}")
            self.LOGGER(__name__, self.name).info("\nBot Stopped. Join https://t.me/animes_cruise for support")
            sys.exit()
        self.LOGGER(__name__, self.name).info("Bot Started!!")
        
        try:
            restart_message = "<b>›› ʜᴇʏ sᴇɴᴘᴀɪ!!\n ɪ'ᴍ ᴀʟɪᴠᴇ ɴᴏᴡ 🍃...</b>"
            await self.send_message(chat_id=self.owner, text=restart_message)
            self.LOGGER(__name__, self.name).info(f"Restart notification sent to owner: {self.owner}")
        except Exception as e:
            self.LOGGER(__name__, self.name).warning(f"Failed to send restart notification to owner: {e}")
        
        self.username = usr_bot_me.username
        # Set Telegram Menu Commands (Users vs Admins)
        try:
            user_commands = [
                BotCommand("start", "↻ sᴛᴀʀᴛ ᴛʜᴇ ʙᴏᴛ"),
                BotCommand("edit", "◈ ᴇᴅɪᴛ ᴄʜᴀɴɴᴇʟ ᴘᴏsᴛ"),
                BotCommand("cancel", "✕ ᴄᴀɴᴄᴇʟ ᴇᴅɪᴛᴏʀ"),
            ]
            admin_commands = user_commands + [
                BotCommand("genlink", "◈ ɢᴇɴᴇʀᴀᴛᴇ sɪɴɢʟᴇ ꜰɪʟᴇ ʟɪɴᴋ"),
                BotCommand("batch", "◈ ɢᴇɴᴇʀᴀᴛᴇ ʙᴀᴛᴄʜ ʟɪɴᴋ"),
                BotCommand("nbatch", "◈ ɢᴇɴᴇʀᴀᴛᴇ ɴ-ꜰɪʟᴇs ʙᴀᴛᴄʜ ʟɪɴᴋ"),
                BotCommand("broadcast", "› ʙʀᴏᴀᴅᴄᴀsᴛ ᴍᴇssᴀɢᴇ"),
                BotCommand("pbroadcast", "› ᴘɪɴɴᴇᴅ ʙʀᴏᴀᴅᴄᴀsᴛ"),
                BotCommand("retrybroadcast", "↻ ʀᴇᴛʀʏ ꜰᴀɪʟᴇᴅ ʙʀᴏᴀᴅᴄᴀsᴛ"),
                BotCommand("users", "✦ ᴛᴏᴛᴀʟ ʙᴏᴛ ᴜsᴇʀs"),
                BotCommand("stats", "✦ sʏsᴛᴇᴍ & ʙᴏᴛ sᴛᴀᴛs"),
                BotCommand("db", "⚙ ᴍᴀɴᴀɢᴇ ᴅʙ ᴄʜᴀɴɴᴇʟs"),
                BotCommand("adddb", "› ᴀᴅᴅ ᴅʙ ᴄʜᴀɴɴᴇʟ"),
                BotCommand("removedb", "› ʀᴇᴍᴏᴠᴇ ᴅʙ ᴄʜᴀɴɴᴇʟ"),
                BotCommand("shortner", "⚙ sʜᴏʀᴛɴᴇʀ sᴇᴛᴛɪɴɢs"),
                BotCommand("ban", "✕ ʙᴀɴ ᴜsᴇʀ"),
                BotCommand("unban", "✓ ᴜɴʙᴀɴ ᴜsᴇʀ"),
                BotCommand("setqr", "✦ sᴇᴛ ᴘᴀʏᴍᴇɴᴛ ǫʀ"),
                BotCommand("addpremium", "✦ ᴀᴅᴅ ᴘʀᴇᴍɪᴜᴍ ᴜsᴇʀ"),
                BotCommand("delpremium", "✕ ʀᴇᴍᴏᴠᴇ ᴘʀᴇᴍɪᴜᴍ ᴜsᴇʀ"),
                BotCommand("premiumusers", "✦ ʟɪsᴛ ᴘʀᴇᴍɪᴜᴍ ᴜsᴇʀs"),
                BotCommand("cleanupusers", "⚙ ᴄʟᴇᴀɴᴜᴘ ᴄᴏʀʀᴜᴘᴛ ᴜsᴇʀs"),
            ]
            await self.set_bot_commands(user_commands, scope=BotCommandScopeDefault())
            for admin_id in self.admins:
                try:
                    await self.set_bot_commands(admin_commands, scope=BotCommandScopeChat(chat_id=admin_id))
                except Exception:
                    pass
            self.LOGGER(__name__, self.name).info("Bot menu commands updated successfully.")
        except Exception as e:
            self.LOGGER(__name__, self.name).warning(f"Failed to set bot commands: {e}")
        self.LOGGER(__name__, self.name).info(f"🔍 START() CALL COMPLETED - PID: {os.getpid()}")
    async def stop(self, *args):
        await super().stop()
        self.LOGGER(__name__, self.name).info("Bot stopped.")


async def web_app():
    app = web.AppRunner(await web_server())
    await app.setup()
    bind_address = "0.0.0.0"
    await web.TCPSite(app, bind_address, PORT).start()
