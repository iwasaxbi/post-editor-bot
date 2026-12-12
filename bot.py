import os
import sys
from datetime import datetime
from aiohttp import web
from pyrogram import Client
from pyrogram.types import BotCommand, BotCommandScopeDefault, BotCommandScopeChat

from plugins import web_server
from config import LOGGER, PORT, OWNER_ID, SHORT_URL, SHORT_API, SHORT_TUT
import asyncio
from helper import MongoDB
from helper.scheduler_worker import scheduler_loop

version = "v1.0.0"


class Bot(Client):
    def __init__(
        self,
        session,
        workers,
        db,
        fsub,
        token,
        admins,
        messages,
        auto_del,
        db_uri,
        db_name,
        api_id,
        api_hash,
        protect,
        disable_btn,
    ):
        super().__init__(
            name=session,
            api_hash=api_hash,
            api_id=api_id,
            plugins={"root": "plugins"},
            workers=workers,
            bot_token=token,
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
        self.reply_text = messages.get("REPLY", "Do not send any useless message in the bot.")
        self.mongodb = MongoDB(db_uri, db_name)
        self.req_channels = []
        self.db_channels = {}
        self.primary_db_channel = db
        self.db_channel = None
        self._scheduler_task = None

    async def start(self):
        self.LOGGER(__name__, self.name).info(f"PROCESS PID: {os.getpid()}")
        await super().start()
        usr_bot_me = await self.get_me()
        self.uptime = datetime.now()

        # Load admins from DB
        try:
            db_admins = await self.mongodb.get_admins_list()
            if db_admins:
                self.admins = list(set(db_admins + [self.owner]))
                self.LOGGER(__name__, self.name).info(f"Loaded {len(self.admins)} admin(s) from database.")
            else:
                await self.mongodb.set_admins_list(self.admins)
                self.LOGGER(__name__, self.name).info("Seeded admins list with config.py defaults.")
        except Exception as e:
            self.LOGGER(__name__, self.name).warning(f"Error loading admins from database: {e}")

        # Sync custom messages
        try:
            self.messages = await self.mongodb.load_and_sync_messages(self.messages)
        except Exception as e:
            self.LOGGER(__name__, self.name).warning(f"Error syncing messages from database: {e}")

        # Load bot settings
        try:
            self.protect = await self.mongodb.get_bot_setting("protect", default=self.protect)
            self.auto_del = await self.mongodb.get_bot_setting("auto_del", default=self.auto_del)
        except Exception as e:
            self.LOGGER(__name__, self.name).warning(f"Error loading bot settings: {e}")

        # Static FSub channels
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
                except Exception:
                    self.LOGGER(__name__, self.name).warning("Bot can't export invite link from Force Sub channel.")
                    sys.exit()

        # Dynamic FSub channels from DB
        try:
            db_fsub_channels = await self.mongodb.get_fsub_channels()
            for channel_id_str, channel_data in db_fsub_channels.items():
                channel_id = int(channel_id_str)
                if channel_id in self.fsub_dict:
                    continue
                try:
                    chat = await self.get_chat(channel_id)
                    channel_data[0] = chat.title
                    self.fsub_dict[channel_id] = channel_data
                    if channel_data[2]:
                        self.req_channels.append(channel_id)
                except Exception as e:
                    self.LOGGER(__name__, self.name).warning(f"Could not load dynamic fsub channel {channel_id}: {e}")
                    await self.mongodb.remove_fsub_channel(channel_id)
        except Exception as e:
            self.LOGGER(__name__, self.name).warning(f"Error loading dynamic fsub channels: {e}")

        await self.mongodb.set_channels(self.req_channels)

        # Optional DB channels (skipped cleanly if not configured)
        try:
            db_channels_data = await self.mongodb.get_db_channels()
            self.db_channels = {}
            self.primary_db_channel = self.db

            for channel_id_str, channel_data in db_channels_data.items():
                channel_id = int(channel_id_str)
                try:
                    chat = await self.get_chat(channel_id)
                    channel_data["name"] = chat.title
                    self.db_channels[channel_id_str] = channel_data
                    if channel_data.get("is_primary", False):
                        self.primary_db_channel = channel_id
                        self.db = channel_id
                except Exception as e:
                    self.LOGGER(__name__, self.name).warning(f"Could not load DB channel {channel_id}: {e}")
                    await self.mongodb.remove_db_channel(channel_id)
        except Exception as e:
            self.LOGGER(__name__, self.name).warning(f"Error loading DB channels: {e}")

        # Shortener settings (kept for compatibility)
        try:
            shortner_settings = await self.mongodb.get_shortner_settings()
            self.short_url = shortner_settings.get("short_url", SHORT_URL)
            self.short_api = shortner_settings.get("short_api", SHORT_API)
            self.tutorial_link = shortner_settings.get("tutorial_link", SHORT_TUT)
            self.shortner_enabled = shortner_settings.get("enabled", False)
        except Exception:
            self.short_url = SHORT_URL
            self.short_api = SHORT_API
            self.tutorial_link = SHORT_TUT
            self.shortner_enabled = False

        # Optional DB channel verification (non-fatal)
        if self.db:
            try:
                self.db_channel = await self.get_chat(self.db)
                self.LOGGER(__name__, self.name).info(f"DB Channel connected: {self.primary_db_channel}")
            except Exception as e:
                self.db_channel = None
                self.LOGGER(__name__, self.name).warning(f"DB Channel skipped: {e}")
        else:
            self.db_channel = None

        await self.mongodb.create_indexes()
        self._scheduler_task = asyncio.create_task(scheduler_loop(self, interval_sec=30))
        self.LOGGER(__name__, self.name).info("Bot Started!!")

        # Restart notification to owner
        if self.owner:
            try:
                restart_message = "<b>›› ʜᴇʏ sᴇɴᴘᴀɪ!!\n ɪ'ᴍ ᴀʟɪᴠᴇ ɴᴏᴡ...</b>"
                await self.send_message(chat_id=self.owner, text=restart_message)
            except Exception as e:
                self.LOGGER(__name__, self.name).warning(f"Failed to send restart notification to owner: {e}")

        self.username = usr_bot_me.username

        # Set Telegram Menu Commands
        try:
            user_commands = [
                BotCommand("start", "↻ sᴛᴀʀᴛ ᴛʜᴇ ʙᴏᴛ"),
                BotCommand("newpost", "✦ ᴄʀᴇᴀᴛᴇ ɴᴇᴡ ᴘᴏsᴛ"),
                BotCommand("edit", "◈ ᴇᴅɪᴛ ᴄʜᴀɴɴᴇʟ ᴘᴏsᴛ"),
                BotCommand("cancel", "✕ ᴄᴀɴᴄᴇʟ ᴇᴅɪᴛᴏʀ"),
            ]
            admin_commands = user_commands + [
                BotCommand("schedule", "⏰ sᴄʜᴇᴅᴜʟᴇ ɴᴇᴡ ᴘᴏsᴛ"),
                BotCommand("scheduled", "📋 ᴠɪᴇᴡ sᴄʜᴇᴅᴜʟᴇᴅ ǫᴜᴇᴜᴇ"),
                BotCommand("broadcast", "› ʙʀᴏᴀᴅᴄᴀsᴛ ᴍᴇssᴀɢᴇ"),
                BotCommand("pbroadcast", "› ᴘɪɴɴᴇᴅ ʙʀᴏᴀᴅᴄᴀsᴛ"),
                BotCommand("users", "✦ ᴛᴏᴛᴀʟ ʙᴏᴛ ᴜsᴇʀs"),
                BotCommand("stats", "✦ sʏsᴛᴇᴍ & ʙᴏᴛ sᴛᴀᴛs"),
                BotCommand("ban", "✕ ʙᴀɴ ᴜsᴇʀ"),
                BotCommand("unban", "✓ ᴜɴʙᴀɴ ᴜsᴇʀ"),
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

    async def stop(self, *args):
        if getattr(self, "_scheduler_task", None):
            self._scheduler_task.cancel()
        await super().stop()
        self.LOGGER(__name__, self.name).info("Bot stopped.")


async def web_app():
    app = web.AppRunner(await web_server())
    await app.setup()
    bind_address = "0.0.0.0"
    await web.TCPSite(app, bind_address, PORT).start()