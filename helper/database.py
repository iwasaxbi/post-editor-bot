import motor.motor_asyncio
from datetime import datetime, timedelta

class MongoDB:
    _instances = {}

    def __new__(cls, uri: str, db_name: str):
        if (uri, db_name) not in cls._instances:
            instance = super().__new__(cls)
            instance.client = motor.motor_asyncio.AsyncIOMotorClient(uri)
            instance.db = instance.client[db_name]

            # 📦 Collections Groupings
            instance.user_data = instance.db["users"]
            instance.settings_data = instance.db["settings"]
            instance.channel_data = instance.db["channels"]
            instance.premium_users = instance.db['pros']
            instance.fsub_status = instance.db['fsub_status']
            instance.request_sub = instance.db['request_sub']
            cls._instances[(uri, db_name)] = instance
        return cls._instances[(uri, db_name)]

    # ============================================================
    # BRIDGE / MISC
    # ============================================================
    async def get_manga_file_data(self, batch_id: str):
        """RepostingBot ke batch_id se file info fetch karne ke liye"""
        return await self.db["recent_batches"].find_one({"_id": batch_id})

    async def load_and_sync_messages(self, defaults: dict = None):
        """Startup pe custom messages/photos DB se load karke sync karta hai.
        Agar DB mein koi key missing hai, to defaults (config.py se) use hoke DB mein save ho jati hai —
        lekin jo already DB mein saved hai wo kabhi overwrite nahi hoti."""
        try:
            data = await self.get_messages_settings()
            if not data:
                data = {}
            if defaults:
                changed = False
                for key, value in defaults.items():
                    if key not in data:
                        data[key] = value
                        changed = True
                if changed:
                    await self.set_messages_settings(data)
            return data
        except Exception:
            return defaults or {}

    async def create_indexes(self):
        await self.fsub_status.create_index([("user_id", 1), ("channel_id", 1)], unique=True)
        await self.fsub_status.create_index([("last_updated", -1)])
        await self.request_sub.create_index([("user_id", 1), ("channel_id", 1)], unique=True)
        await self.request_sub.create_index([("status", 1)])
        await self.request_sub.create_index([("submitted_at", -1)])

    async def set_channels(self, channels: list[int]):
        await self.settings_data.update_one({"_id": "global_channels"}, {"$set": {"channels": channels}}, upsert=True)

    async def get_channels(self) -> list[int]:
        data = await self.settings_data.find_one({"_id": "global_channels"})
        return data.get("channels", []) if data else []

    async def add_channel_user(self, channel_id: int, user_id: int):
        await self.channel_data.update_one({"_id": channel_id}, {"$addToSet": {"users": user_id}}, upsert=True)

    async def remove_channel_user(self, channel_id: int, user_id: int):
        await self.channel_data.update_one({"_id": channel_id}, {"$pull": {"users": user_id}})

    async def get_channel_users(self, channel_id: int) -> list[int]:
        doc = await self.channel_data.find_one({"_id": channel_id}, {"users": 1})
        return doc.get("users", []) if doc else []

    async def is_user_in_channel(self, channel_id: int, user_id: int) -> bool:
        doc = await self.channel_data.find_one({"_id": channel_id, "users": {"$in": [user_id]}}, {"_id": 1})
        return doc is not None

    async def add_pro(self, user_id: int, expiry_date: datetime = None):
        try:
            await self.premium_users.update_one({'_id': user_id}, {'$set': {'expiry_date': expiry_date}}, upsert=True)
            return True
        except: return False

    async def remove_pro(self, user_id: int):
        try:
            await self.premium_users.delete_one({'_id': user_id})
            return True
        except: return False

    async def is_pro(self, user_id: int):
        doc = await self.premium_users.find_one({'_id': user_id})
        if not doc: return False
        if 'expiry_date' not in doc or doc['expiry_date'] is None: return True
        return doc['expiry_date'] > datetime.now()

    async def get_pros_list(self):
        current_time = datetime.now()
        cursor = self.premium_users.find({'$or': [{'expiry_date': None}, {'expiry_date': {'$exists': False}}, {'expiry_date': {'$gt': current_time}}]}, {"_id": 1})
        return [doc['_id'] async for doc in cursor]

    async def get_expiry_date(self, user_id: int) -> datetime:
        doc = await self.premium_users.find_one({'_id': user_id}, {"expiry_date": 1})
        return doc.get('expiry_date') if doc else None

    async def present_user(self, user_id: int) -> bool:
        return bool(await self.user_data.find_one({'_id': user_id}, {"_id": 1}))

    async def add_user(self, user_id: int, ban: bool = False, username: str = None, first_name: str = None):
        # FIX: pehle insert_one tha — same user ke liye 2 jagah se ek saath save hone par
        # DuplicateKeyError aata tha. Ab upsert + $setOnInsert: user na ho toh banta hai,
        # already ho toh kuch overwrite nahi hota. Signature same hai (purane callers safe).
        await self.user_data.update_one(
            {'_id': user_id},
            {'$setOnInsert': {
                'ban': ban,
                'username': username,
                'first_name': first_name,
                'joined_at': datetime.now(),
                'active': True
            }},
            upsert=True
        )

    async def update_user_info(self, user_id: int, username: str = None, first_name: str = None):
        await self.user_data.update_one(
            {'_id': user_id},
            {'$set': {'username': username, 'first_name': first_name}}
        )

    async def get_users_list(self, limit: int = 50, skip: int = 0) -> list:
        cursor = self.user_data.find({}).sort('joined_at', -1).skip(skip).limit(limit)
        return [doc async for doc in cursor]

    async def get_total_users_count(self) -> int:
        return await self.user_data.count_documents({})

    async def search_user(self, query: str) -> dict:
        if query.lstrip('-').isdigit():
            return await self.user_data.find_one({'_id': int(query)})
        return await self.user_data.find_one({'username': {'$regex': f'^{query.lstrip("@")}$', '$options': 'i'}})

    async def full_userbase(self) -> list[int]:
        cursor = self.user_data.find({}, {"_id": 1})
        return [doc['_id'] async for doc in cursor]

    async def del_user(self, user_id: int):
        await self.user_data.delete_one({'_id': user_id})

    # ---------- SOFT-DELETE SYSTEM (users kabhi lose na ho) ----------
    # Broadcast me block/deactivated user ko DELETE karne ke bajaye sirf "inactive" mark karte hain.
    # full_userbase()/del_user() jaise purane functions waise hi hain (koi purana feature nahi tootta).
    async def mark_inactive(self, user_id: int, reason: str = "blocked"):
        # reason: "blocked" (default: block/deactivated) ya "not_started" (user ne bot kabhi start hi nahi kiya)
        await self.user_data.update_one(
            {'_id': user_id},
            {'$set': {'active': False, 'inactive_reason': reason, 'inactive_since': datetime.now()}}
        )

    async def mark_active(self, user_id: int):
        # Sirf tab write hota hai jab user inactive ho (normal /start pe extra DB write nahi)
        await self.user_data.update_one(
            {'_id': user_id, 'active': False},
            {'$set': {'active': True}, '$unset': {'inactive_since': "", 'inactive_reason': ""}}
        )

    async def active_userbase(self) -> list[int]:
        # 'active' field na ho (purane users) toh bhi active maane jaate hain
        cursor = self.user_data.find({'active': {'$ne': False}}, {"_id": 1})
        return [doc['_id'] async for doc in cursor]

    async def get_user_counts(self) -> dict:
        total = await self.user_data.count_documents({})
        inactive = await self.user_data.count_documents({'active': False})
        not_started = await self.user_data.count_documents({'active': False, 'inactive_reason': 'not_started'})
        return {'total': total, 'inactive': inactive, 'active': total - inactive, 'not_started': not_started}

    async def ban_user(self, user_id: int):
        await self.user_data.update_one({'_id': user_id}, {'$set': {'ban': True}})

    async def unban_user(self, user_id: int):
        await self.user_data.update_one({'_id': user_id}, {'$set': {'ban': False}})

    async def is_banned(self, user_id: int) -> bool:
        user = await self.user_data.find_one({'_id': user_id}, {"ban": 1})
        return user.get('ban', False) if user else False

    async def set_fsub_channels(self, fsub_data: dict):
        await self.settings_data.update_one({"_id": "fsub_channels"}, {"$set": {"channels": fsub_data}}, upsert=True)

    async def get_fsub_channels(self) -> dict:
        data = await self.settings_data.find_one({"_id": "fsub_channels"})
        return data.get("channels", {}) if data else {}

    async def add_fsub_channel(self, channel_id: int, channel_data: list):
        current_data = await self.get_fsub_channels()
        current_data[str(channel_id)] = channel_data
        await self.set_fsub_channels(current_data)

    async def remove_fsub_channel(self, channel_id: int):
        current_data = await self.get_fsub_channels()
        current_data.pop(str(channel_id), None)
        await self.set_fsub_channels(current_data)

    async def set_shortner_settings(self, shortner_data: dict):
        await self.settings_data.update_one({"_id": "shortner_settings"}, {"$set": {"settings": shortner_data}}, upsert=True)

    async def get_shortner_settings(self) -> dict:
        data = await self.settings_data.find_one({"_id": "shortner_settings"})
        return data.get("settings", {}) if data else {}

    async def update_shortner_setting(self, key: str, value: str):
        current_data = await self.get_shortner_settings()
        current_data[key] = value
        await self.set_shortner_settings(current_data)

    async def get_shortner_status(self) -> bool:
        settings = await self.get_shortner_settings()
        return settings.get('enabled', True)

    async def set_shortner_status(self, enabled: bool):
        await self.update_shortner_setting('enabled', enabled)

    async def update_fsub_status(self, user_id: int, channel_id: int, status: str):
        await self.fsub_status.update_one({"user_id": user_id, "channel_id": channel_id}, {"$set": {"status": status, "last_updated": datetime.now()}}, upsert=True)

    async def get_fsub_status(self, user_id: int, channel_id: int) -> str:
        doc = await self.fsub_status.find_one({"user_id": user_id, "channel_id": channel_id}, {"status": 1})
        return doc.get("status") if doc else None

    async def remove_fsub_status(self, user_id: int, channel_id: int):
        await self.fsub_status.delete_one({"user_id": user_id, "channel_id": channel_id})

    async def get_user_fsub_statuses(self, user_id: int) -> dict:
        cursor = self.fsub_status.find({"user_id": user_id})
        statuses = {}
        async for doc in cursor: statuses[doc["channel_id"]] = doc["status"]
        return statuses

    async def clear_expired_fsub_statuses(self, days: int = 7):
        cutoff_date = datetime.now() - timedelta(days=days)
        await self.fsub_status.delete_many({"last_updated": {"$lt": cutoff_date}})

    async def add_join_request(self, user_id: int, channel_id: int, request_id: int = None):
        await self.request_sub.update_one({"user_id": user_id, "channel_id": channel_id}, {"$set": {"request_id": request_id, "status": "pending", "submitted_at": datetime.now(), "last_updated": datetime.now()}}, upsert=True)

    async def update_join_request_status(self, user_id: int, channel_id: int, status: str):
        await self.request_sub.update_one({"user_id": user_id, "channel_id": channel_id}, {"$set": {"status": status, "last_updated": datetime.now()}})

    async def get_join_request_status(self, user_id: int, channel_id: int) -> str:
        doc = await self.request_sub.find_one({"user_id": user_id, "channel_id": channel_id}, {"status": 1})
        return doc.get("status") if doc else None

    async def has_submitted_join_request(self, user_id: int, channel_id: int) -> bool:
        doc = await self.request_sub.find_one({"user_id": user_id, "channel_id": channel_id}, {"_id": 1})
        return doc is not None

    async def remove_join_request(self, user_id: int, channel_id: int):
        await self.request_sub.delete_one({"user_id": user_id, "channel_id": channel_id})

    async def get_pending_requests_for_channel(self, channel_id: int) -> list:
        cursor = self.request_sub.find({"channel_id": channel_id, "status": "pending"})
        requests = []
        async for doc in cursor:
            requests.append({"user_id": doc["user_id"], "request_id": doc.get("request_id"), "submitted_at": doc["submitted_at"]})
        return requests

    async def clear_old_join_requests(self, days: int = 30):
        cutoff_date = datetime.now() - timedelta(days=days)
        await self.request_sub.delete_many({"submitted_at": {"$lt": cutoff_date}})

    async def cleanup_database(self):
        try:
            await self.clear_expired_fsub_statuses(7)
            await self.clear_old_join_requests(30)
            await self.cleanup_orphaned_records()
            return True
        except: return False

    async def cleanup_orphaned_records(self):
        try:
            users = await self.full_userbase()
            await self.fsub_status.delete_many({"user_id": {"$nin": users}})
            await self.request_sub.delete_many({"user_id": {"$nin": users}})
            return True
        except: return False

    async def get_comprehensive_fsub_statistics(self):
        try:
            fsub_count = await self.fsub_status.count_documents({})
            request_count = await self.request_sub.count_documents({})
            status_breakdown = {}
            async for doc in self.fsub_status.aggregate([{"$group": {"_id": "$status", "count": {"$sum": 1}}}]): status_breakdown[doc["_id"]] = doc["count"]
            channel_stats = {}
            async for doc in self.fsub_status.aggregate([{"$group": {"_id": "$channel_id", "count": {"$sum": 1}}}]): channel_stats[doc["_id"]] = doc["count"]
            return {"total_fsub_records": fsub_count, "total_join_requests": request_count, "status_breakdown": status_breakdown, "channel_statistics": channel_stats}
        except: return {}

    async def get_user_activity_summary(self, user_id: int):
        try:
            fsub_statuses = await self.get_user_fsub_statuses(user_id)
            join_requests = []
            async for doc in self.request_sub.find({"user_id": user_id}):
                join_requests.append({"channel_id": doc["channel_id"], "status": doc["status"], "submitted_at": doc["submitted_at"]})
            return {"user_id": user_id, "is_banned": await self.is_banned(user_id), "is_premium": await self.is_pro(user_id), "fsub_statuses": fsub_statuses, "join_request_history": join_requests}
        except: return {}

    async def get_channel_activity_summary(self, channel_id: int):
        try:
            channel_users = await self.get_channel_users(channel_id)
            return {"channel_id": channel_id, "total_users": len(channel_users)}
        except: return {}

    async def bulk_update_user_statuses(self, updates: list):
        try:
            ops = [{"updateOne": {"filter": {"user_id": u["user_id"], "channel_id": u["channel_id"]}, "update": {"$set": {"status": u["status"], "last_updated": datetime.now()}}, "upsert": True}} for u in updates]
            if ops: return await self.fsub_status.bulk_write(ops)
        except: return None

    async def sync_channel_members(self, channel_id: int, current_members: list):
        try:
            stored_users = await self.get_channel_users(channel_id)
            for user_id in (set(current_members) - set(stored_users)):
                await self.add_channel_user(channel_id, user_id)
                await self.update_fsub_status(user_id, channel_id, "joined")
            for user_id in (set(stored_users) - set(current_members)):
                await self.remove_channel_user(channel_id, user_id)
                await self.update_fsub_status(user_id, channel_id, "left")
            return {"synced": True}
        except: return {"synced": False}

    async def get_fsub_statistics(self):
        try: return {"fsub_status_records": await self.fsub_status.count_documents({}), "join_request_records": await self.request_sub.count_documents({}), "pending_requests": await self.request_sub.count_documents({"status": "pending"})}
        except: return {}

    # ============================================================
    # DB CHANNELS (multi-db-channel support)
    # ============================================================
    async def set_db_channels(self, db_channels_data: dict):
        await self.settings_data.update_one({"_id": "db_channels"}, {"$set": {"channels": db_channels_data}}, upsert=True)

    async def get_db_channels(self) -> dict:
        doc = await self.settings_data.find_one({"_id": "db_channels"})
        return doc.get("channels", {}) if doc else {}

    async def add_db_channel(self, channel_id: int, channel_data: dict):
        d = await self.get_db_channels()
        d[str(channel_id)] = channel_data
        await self.set_db_channels(d)

    async def remove_db_channel(self, channel_id: int):
        d = await self.get_db_channels()
        d.pop(str(channel_id), None)
        await self.set_db_channels(d)

    async def set_primary_db_channel(self, channel_id: int):
        """Naya primary DB channel set karta hai + db_channels dict ke andar is_primary flags update karta hai."""
        d = await self.get_db_channels()
        for cid, data in d.items():
            data["is_primary"] = (str(cid) == str(channel_id))
        await self.set_db_channels(d)
        await self.settings_data.update_one(
            {"_id": "primary_db_channel"},
            {"$set": {"channel_id": channel_id}},
            upsert=True
        )

    async def get_primary_db_channel(self):
        doc = await self.settings_data.find_one({"_id": "primary_db_channel"})
        return doc.get("channel_id") if doc else None

    async def toggle_db_channel_status(self, channel_id: int):
        """is_active flag ko flip karta hai, naya status return karta hai (ya None agar channel na mila)."""
        d = await self.get_db_channels()
        key = str(channel_id)
        if key not in d:
            return None
        current = d[key].get("is_active", True)
        d[key]["is_active"] = not current
        await self.set_db_channels(d)
        return d[key]["is_active"]

    # ============================================================
    # BOT / MESSAGE / ADMIN SETTINGS
    # ============================================================
    async def set_bot_settings(self, settings_data: dict):
        await self.settings_data.update_one({"_id": "bot_settings"}, {"$set": {"settings": settings_data}}, upsert=True)

    async def get_bot_settings(self) -> dict:
        doc = await self.settings_data.find_one({"_id": "bot_settings"})
        return doc.get("settings", {}) if doc else {}

    async def update_bot_setting(self, key: str, value):
        d = await self.get_bot_settings()
        d[key] = value
        await self.set_bot_settings(d)

    async def get_bot_setting(self, key: str, default=None): return (await self.get_bot_settings()).get(key, default)

    async def set_messages_settings(self, messages_data: dict):
        await self.settings_data.update_one({"_id": "messages_settings"}, {"$set": {"messages": messages_data}}, upsert=True)

    async def get_messages_settings(self) -> dict:
        doc = await self.settings_data.find_one({"_id": "messages_settings"})
        return doc.get("messages", {}) if doc else {}

    async def update_message_setting(self, key: str, value: str):
        d = await self.get_messages_settings()
        d[key] = value
        await self.set_messages_settings(d)

    async def get_message_setting(self, key: str, default: str = ""): return (await self.get_messages_settings()).get(key, default)

    async def set_admins_list(self, admins_list: list): await self.settings_data.update_one({"_id": "admins_list"}, {"$set": {"admins": admins_list}}, upsert=True)

    async def get_admins_list(self) -> list:
        doc = await self.settings_data.find_one({"_id": "admins_list"})
        return doc.get("admins", []) if doc else []

    async def add_admin(self, admin_id: int):
        d = await self.get_admins_list()
        if admin_id not in d: d.append(admin_id); await self.set_admins_list(d); return True
        return False

    async def remove_admin(self, admin_id: int):
        d = await self.get_admins_list()
        if admin_id in d: d.remove(admin_id); await self.set_admins_list(d); return True
        return False

    async def get_daily_usage(self, user_id: int) -> int:
        d = await self.settings_data.find_one({"_id": f"daily_usage_{user_id}"})
        return d.get("count", 0) if d and d.get("date") == datetime.now().strftime("%Y-%m-%d") else 0

    async def increment_daily_usage(self, user_id: int) -> int:
        c = await self.get_daily_usage(user_id) + 1
        await self.settings_data.update_one({"_id": f"daily_usage_{user_id}"}, {"$set": {"count": c, "date": datetime.now().strftime("%Y-%m-%d")}}, upsert=True)
        return c

    async def get_daily_limit(self) -> int: return await self.get_bot_setting("free_daily_limit", default=10)
    async def set_daily_limit(self, limit: int): await self.update_bot_setting("free_daily_limit", limit)

    # ============================================================
    # RANDOM PHOTOS POOL (START / FSUB / HOME / ABOUT / WAIT_TIMER / DELIVERY)
    # ============================================================
    async def get_random_photos(self, photo_type: str) -> list:
        doc = await self.settings_data.find_one({"_id": f"random_photos_{photo_type}"})
        return doc.get("photos", []) if doc else []

    async def add_random_photo(self, photo_type: str, file_id: str) -> bool:
        pool = await self.get_random_photos(photo_type)
        if file_id in pool:
            return False
        pool.append(file_id)
        await self.settings_data.update_one(
            {"_id": f"random_photos_{photo_type}"},
            {"$set": {"photos": pool}},
            upsert=True
        )
        return True

    async def remove_random_photo(self, photo_type: str, index: int) -> bool:
        """index is 1-based (as shown to the user)."""
        pool = await self.get_random_photos(photo_type)
        if index < 1 or index > len(pool):
            return False
        pool.pop(index - 1)
        await self.settings_data.update_one(
            {"_id": f"random_photos_{photo_type}"},
            {"$set": {"photos": pool}},
            upsert=True
        )
        return True

    async def clear_random_photos(self, photo_type: str):
        await self.settings_data.update_one(
            {"_id": f"random_photos_{photo_type}"},
            {"$set": {"photos": []}},
            upsert=True
        )

    # ============================================================
    # POST MANAGER — CATEGORY CHANNELS
    # (entries always store: channel_id, name — "title" kept as
    #  an alias too so any older code reading "title" still works)
    # ============================================================
    async def get_category_channels(self, category: str) -> list:
        doc = await self.settings_data.find_one({"_id": f"category_channels_{category}"})
        return doc.get("channels", []) if doc else []

    async def set_category_channels(self, category: str, channels: list):
        await self.settings_data.update_one(
            {"_id": f"category_channels_{category}"},
            {"$set": {"channels": channels}},
            upsert=True
        )

    async def add_category_channel(self, category: str, channel_id: int, name: str = ""):
        channels = await self.get_category_channels(category)
        if not any(str(c.get("channel_id")) == str(channel_id) for c in channels):
            channels.append({"channel_id": channel_id, "name": name, "title": name})
            await self.set_category_channels(category, channels)
        return channels

    async def remove_category_channel(self, category: str, channel_id: int):
        channels = await self.get_category_channels(category)
        channels = [c for c in channels if str(c.get("channel_id")) != str(channel_id)]
        await self.set_category_channels(category, channels)
        return channels

    # Aliases used by post_manager_settings.py (part 1) — same behaviour,
    # different names, kept separate so both call-sites work as written.
    async def add_post_channel(self, category: str, channel_id: int, channel_name: str = ""):
        return await self.add_category_channel(category, channel_id, channel_name)

    async def remove_post_channel(self, category: str, channel_id: int):
        return await self.remove_category_channel(category, channel_id)

    # ============================================================
    # POST TEMPLATES (per category: banner + caption + custom url button)
    # Stored in a dedicated collection keyed by "category" field,
    # matching the raw db_coll access used in pm_setbtn / pm_rmbtn.
    # ============================================================
    async def get_post_template(self, category: str) -> dict:
        doc = await self.db["post_templates"].find_one({"category": category})
        if not doc:
            return {}
        doc.pop("_id", None)
        doc.pop("category", None)
        return doc

    async def set_post_template(self, category: str, banner_file_id: str = "", caption_format: str = ""):
        await self.db["post_templates"].update_one(
            {"category": category},
            {"$set": {"banner_file_id": banner_file_id, "caption_format": caption_format}},
            upsert=True
        )

    # ============================================================
    # POST SETTINGS (per category toggles: notify / protected / formatting)
    # ============================================================
    async def get_post_settings(self, category: str) -> dict:
        doc = await self.db["post_settings"].find_one({"category": category})
        if not doc:
            return {}
        doc.pop("_id", None)
        doc.pop("category", None)
        return doc

    async def set_post_setting(self, category: str, key: str, value):
        await self.db["post_settings"].update_one(
            {"category": category},
            {"$set": {key: value}},
            upsert=True
        )

    # ============================================================
    # RECENT BATCHES (Post Manager batch-posting flow ke liye)
    # ============================================================
    async def get_recent_batch(self, batch_id: str) -> dict:
        return await self.db["recent_batches"].find_one({"_id": batch_id})

    async def update_recent_batch(self, batch_id: str, updates: dict):
        await self.db["recent_batches"].update_one(
            {"_id": batch_id},
            {
                "$set": {**updates, "updated_at": datetime.now()},
                "$setOnInsert": {"created_at": datetime.now(), "timestamp": datetime.now().timestamp()},
            },
            upsert=True
        )

    async def save_recent_batch(self, batch_id: str, batch_data: dict):
        """Recent posted batch ko DB mein save karta hai (channel_post.py ke liye)."""
        await self.db["recent_batches"].update_one(
            {"_id": batch_id},
            {
                "$set": {**batch_data, "updated_at": datetime.now()},
                "$setOnInsert": {"created_at": datetime.now(), "timestamp": datetime.now().timestamp()},
            },
            upsert=True
        )

    async def delete_recent_batch(self, batch_id: str):
        await self.db["recent_batches"].delete_one({"_id": batch_id})

    async def save_posted_message_ids(self, batch_id: str, posted_map: dict):
        await self.db["recent_batches"].update_one(
            {"_id": batch_id},
            {"$set": {"posted_message_ids": posted_map, "updated_at": datetime.now()}},
            upsert=True
        )

    async def get_all_pending_batches(self) -> list:
        """Saare batches jo abhi tak fully 'posted' status pe nahi pahunche."""
        cursor = self.db["recent_batches"].find({"status": {"$ne": "posted"}})
        results = []
        async for doc in cursor:
            doc["batch_id"] = doc.get("_id")
            if "timestamp" not in doc:
                doc["timestamp"] = doc.get("created_at", datetime.now()).timestamp() if isinstance(doc.get("created_at"), datetime) else 0
            if "file_count" not in doc:
                doc["file_count"] = len(doc.get("messages", []))
            results.append(doc)
        return results

    async def clear_old_batches(self, max_age_hours: int = 24):
        """max_age_hours=0 -> saare pending batches clear kar deta hai."""
        cutoff = datetime.now() - timedelta(hours=max_age_hours)
        await self.db["recent_batches"].delete_many({
            "status": {"$ne": "posted"},
            "$or": [
                {"created_at": {"$lt": cutoff}},
                {"created_at": {"$exists": False}},
            ]
        })

    # ============================================================
    # REFER & EARN (credits system)
    # ============================================================
    async def get_refer_data(self, user_id: int) -> dict:
        doc = await self.settings_data.find_one({"_id": f"refer_{user_id}"})
        return {
            "credits": doc.get("credits", 0) if doc else 0,
            "referral_count": doc.get("referral_count", 0) if doc else 0,
        }

    async def add_referral(self, referrer_id: int, referred_id: int) -> bool:
        doc = await self.settings_data.find_one({"_id": f"refer_{referrer_id}"})
        referred_list = doc.get("referred_users", []) if doc else []
        if referred_id in referred_list:
            return False
        referred_list.append(referred_id)
        await self.settings_data.update_one(
            {"_id": f"refer_{referrer_id}"},
            {
                "$set": {"referred_users": referred_list},
                "$inc": {"credits": 20, "referral_count": 1}
            },
            upsert=True
        )
        return True

    async def use_refer_credit(self, user_id: int) -> bool:
        doc = await self.settings_data.find_one({"_id": f"refer_{user_id}"})
        credits = doc.get("credits", 0) if doc else 0
        if credits > 0:
            await self.settings_data.update_one(
                {"_id": f"refer_{user_id}"},
                {"$inc": {"credits": -1}}
            )
            return True
        return False    

    async def get_free_wait_seconds(self) -> int:
        return await self.get_bot_setting("free_wait_seconds", default=0)

    async def set_free_wait_seconds(self, seconds: int):
        await self.update_bot_setting("free_wait_seconds", seconds) 

    async def save_failed_broadcast(self, user_ids: list, source_chat_id: int, source_msg_id: int, buttons_text: str = ""):
        """
        Broadcast ke baad jo users ko message nahi gaya (blocked/deleted ke alawa),
        unki list save karo taaki /retrybroadcast se dubara bheja ja sake.
        buttons_text bhi save karte hain taaki retry me same buttons dubara ban sakein.
        """
        await self.settings_data.update_one(
            {"_id": "failed_broadcast_users"},
            {"$set": {
                "user_ids": user_ids,
                "source_chat_id": source_chat_id,
                "source_msg_id": source_msg_id,
                "buttons_text": buttons_text,
            }},
            upsert=True
        )

    async def get_failed_broadcast(self) -> dict | None:
        return await self.settings_data.find_one({"_id": "failed_broadcast_users"})

    def _broadcast_progress_id(self, source_chat_id: int, source_msg_id: int) -> str:
        return f"broadcast_progress_{source_chat_id}_{source_msg_id}"

    async def save_broadcast_progress(
        self, source_chat_id: int, source_msg_id: int, done_ids: list, failed_ids: list,
        successful: int, blocked: int, deleted: int, unsuccessful: int
    ):
        """
        Broadcast chalte waqt beech-beech me progress save karo, taaki bot restart/crash
        ho jaye toh /broadcast dubara chalane par sirf bache hue users ko bheja jaye.
        """
        await self.settings_data.update_one(
            {"_id": self._broadcast_progress_id(source_chat_id, source_msg_id)},
            {"$set": {
                "done_ids": done_ids,
                "failed_ids": failed_ids,
                "successful": successful,
                "blocked": blocked,
                "deleted": deleted,
                "unsuccessful": unsuccessful,
            }},
            upsert=True
        )

    async def get_broadcast_progress(self, source_chat_id: int, source_msg_id: int) -> dict | None:
        return await self.settings_data.find_one({"_id": self._broadcast_progress_id(source_chat_id, source_msg_id)})

    async def clear_broadcast_progress(self, source_chat_id: int, source_msg_id: int):
        await self.settings_data.delete_one({"_id": self._broadcast_progress_id(source_chat_id, source_msg_id)})

    async def get_last_shown_photo(self, photo_type: str) -> str:
        doc = await self.settings_data.find_one({"_id": f"last_shown_{photo_type}"})
        return doc.get("file_id", "") if doc else ""

    async def set_last_shown_photo(self, photo_type: str, file_id: str):
        await self.settings_data.update_one(
            {"_id": f"last_shown_{photo_type}"},
            {"$set": {"file_id": file_id}},
            upsert=True
        )

    async def cleanup_corrupt_users(self) -> int:
        """Non-integer _id waale corrupt entries (settings docs jo galti se users collection mein aa gaye) hata deta hai."""
        cursor = self.user_data.find({}, {"_id": 1})
        bad_ids = []
        async for doc in cursor:
            if not isinstance(doc["_id"], int):
                bad_ids.append(doc["_id"])
        if bad_ids:
            await self.user_data.delete_many({"_id": {"$in": bad_ids}})
        return len(bad_ids)