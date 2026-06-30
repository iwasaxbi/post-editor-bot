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
            instance.settings_data = instance.db["settings"]    # ✅ FIX: Isolated configuration data
            instance.channel_data = instance.db["channels"]
            instance.premium_users = instance.db['pros']
            instance.fsub_status = instance.db['fsub_status']  
            instance.request_sub = instance.db['request_sub']  
            cls._instances[(uri, db_name)] = instance
        return cls._instances[(uri, db_name)]

    async def create_indexes(self):
        """🚀 Call this method during your main bot startup initialization to ensure optimal query performance"""
        await self.fsub_status.create_index([("user_id", 1), ("channel_id", 1)], unique=True)
        await self.fsub_status.create_index([("last_updated", -1)])
        await self.request_sub.create_index([("user_id", 1), ("channel_id", 1)], unique=True)
        await self.request_sub.create_index([("status", 1)])
        await self.request_sub.create_index([("submitted_at", -1)])

    async def set_channels(self, channels: list[int]):
        await self.settings_data.update_one(
            {"_id": "global_channels"},
            {"$set": {"channels": channels}},
            upsert=True
        )

    async def get_channels(self) -> list[int]:
        data = await self.settings_data.find_one({"_id": "global_channels"})
        return data.get("channels", []) if data else []

    async def add_channel_user(self, channel_id: int, user_id: int):
        await self.channel_data.update_one(
            {"_id": channel_id},
            {"$addToSet": {"users": user_id}},
            upsert=True
        )

    async def remove_channel_user(self, channel_id: int, user_id: int):
        await self.channel_data.update_one(
            {"_id": channel_id},
            {"$pull": {"users": user_id}}
        )

    async def get_channel_users(self, channel_id: int) -> list[int]:
        doc = await self.channel_data.find_one({"_id": channel_id}, {"users": 1})
        return doc.get("users", []) if doc else []

    async def is_user_in_channel(self, channel_id: int, user_id: int) -> bool:
        doc = await self.channel_data.find_one(
            {"_id": channel_id, "users": {"$in": [user_id]}},
            {"_id": 1}
        )
        return doc is not None

    # ✅ PRO FEATURES

    async def add_pro(self, user_id: int, expiry_date: datetime = None):
        try:
            await self.premium_users.update_one(
                {'_id': user_id},
                {'$set': {'expiry_date': expiry_date}},
                upsert=True
            )
            return True
        except Exception as e:
            print(f"Failed to add premium user: {e}")
            return False

    async def remove_pro(self, user_id: int):
        try:
            await self.premium_users.delete_one({'_id': user_id})
            return True
        except Exception as e:
            print(f"Failed to remove premium user: {e}")
            return False

    async def is_pro(self, user_id: int):
        doc = await self.premium_users.find_one({'_id': user_id})
        if not doc:
            return False
        if 'expiry_date' not in doc:
            return True  
        if doc['expiry_date'] is None:
            return True  
        return doc['expiry_date'] > datetime.now()

    async def get_pros_list(self):
        current_time = datetime.now()
        cursor = self.premium_users.find({
            '$or': [
                {'expiry_date': None},  
                {'expiry_date': {'$exists': False}},  
                {'expiry_date': {'$gt': current_time}}  
            ]
        }, {"_id": 1})
        return [doc['_id'] async for doc in cursor]
        
    async def get_expiry_date(self, user_id: int) -> datetime:
        doc = await self.premium_users.find_one({'_id': user_id}, {"expiry_date": 1})
        return doc.get('expiry_date') if doc else None

    # ✅ USER FUNCTIONS

    async def present_user(self, user_id: int) -> bool:
        found = await self.user_data.find_one({'_id': user_id}, {"_id": 1})
        return bool(found)

    async def add_user(self, user_id: int, ban: bool = False):
        await self.user_data.insert_one({'_id': user_id, 'ban': ban})

    async def full_userbase(self) -> list[int]:
        # ✅ Optimized with strict projection and context insulation
        cursor = self.user_data.find({}, {"_id": 1})
        return [doc['_id'] async for doc in cursor]

    async def del_user(self, user_id: int):
        await self.user_data.delete_one({'_id': user_id})

    async def ban_user(self, user_id: int):
        await self.user_data.update_one({'_id': user_id}, {'$set': {'ban': True}})

    async def unban_user(self, user_id: int):
        await self.user_data.update_one({'_id': user_id}, {'$set': {'ban': False}})

    async def is_banned(self, user_id: int) -> bool:
        user = await self.user_data.find_one({'_id': user_id}, {"ban": 1})
        return user.get('ban', False) if user else False

    # ✅ FSUB CHANNELS FUNCTIONS

    async def set_fsub_channels(self, fsub_data: dict):
        await self.settings_data.update_one(
            {"_id": "fsub_channels"},
            {"$set": {"channels": fsub_data}},
            upsert=True
        )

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

    # ✅ SHORTENER SETTINGS FUNCTIONS

    async def set_shortner_settings(self, shortner_data: dict):
        await self.settings_data.update_one(
            {"_id": "shortner_settings"},
            {"$set": {"settings": shortner_data}},
            upsert=True
        )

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

    # ✅ FSUB STATUS COLLECTION FUNCTIONS

    async def update_fsub_status(self, user_id: int, channel_id: int, status: str):
        await self.fsub_status.update_one(
            {"user_id": user_id, "channel_id": channel_id},
            {"$set": {"status": status, "last_updated": datetime.now()}},
            upsert=True
        )

    async def get_fsub_status(self, user_id: int, channel_id: int) -> str:
        doc = await self.fsub_status.find_one({"user_id": user_id, "channel_id": channel_id}, {"status": 1})
        return doc.get("status") if doc else None

    async def remove_fsub_status(self, user_id: int, channel_id: int):
        await self.fsub_status.delete_one({"user_id": user_id, "channel_id": channel_id})

    async def get_user_fsub_statuses(self, user_id: int) -> dict:
        cursor = self.fsub_status.find({"user_id": user_id})
        statuses = {}
        async for doc in cursor:
            statuses[doc["channel_id"]] = doc["status"]
        return statuses

    async def clear_expired_fsub_statuses(self, days: int = 7):
        cutoff_date = datetime.now() - timedelta(days=days)
        await self.fsub_status.delete_many({"last_updated": {"$lt": cutoff_date}})

    # ✅ REQUEST SUB COLLECTION FUNCTIONS

    async def add_join_request(self, user_id: int, channel_id: int, request_id: int = None):
        await self.request_sub.update_one(
            {"user_id": user_id, "channel_id": channel_id},
            {"$set": {
                "request_id": request_id,
                "status": "pending",
                "submitted_at": datetime.now(),
                "last_updated": datetime.now()
            }},
            upsert=True
        )

    async def update_join_request_status(self, user_id: int, channel_id: int, status: str):
        await self.request_sub.update_one(
            {"user_id": user_id, "channel_id": channel_id},
            {"$set": {"status": status, "last_updated": datetime.now()}}
        )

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
            requests.append({
                "user_id": doc["user_id"],
                "request_id": doc.get("request_id"),
                "submitted_at": doc["submitted_at"]
            })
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
        except Exception as e:
            print(f"Database cleanup error: {e}")
            return False

    async def cleanup_orphaned_records(self):
        try:
            users = await self.full_userbase()
            # Clean collections using accurate reference scope
            await self.fsub_status.delete_many({"user_id": {"$nin": users}})
            await self.request_sub.delete_many({"user_id": {"$nin": users}})
            return True
        except Exception as e:
            print(f"Error cleaning orphaned records: {e}")
            return False

    async def get_comprehensive_fsub_statistics(self):
        try:
            fsub_count = await self.fsub_status.count_documents({})
            request_count = await self.request_sub.count_documents({})
            pending_requests = await self.request_sub.count_documents({"status": "pending"})
            approved_requests = await self.request_sub.count_documents({"status": "approved"})
            rejected_requests = await self.request_sub.count_documents({"status": "rejected"})
            
            status_breakdown = {}
            async for doc in self.fsub_status.aggregate([
                {"$group": {"_id": "$status", "count": {"$sum": 1}}}
            ]):
                status_breakdown[doc["_id"]] = doc["count"]
            
            channel_stats = {}
            async for doc in self.fsub_status.aggregate([
                {"$group": {"_id": "$channel_id", "count": {"$sum": 1}}}
            ]):
                channel_stats[doc["_id"]] = doc["count"]
            
            yesterday = datetime.now() - timedelta(days=1)
            recent_fsub_updates = await self.fsub_status.count_documents({"last_updated": {"$gte": yesterday}})
            recent_requests = await self.request_sub.count_documents({"submitted_at": {"$gte": yesterday}})
            
            return {
                "total_fsub_records": fsub_count,
                "total_join_requests": request_count,
                "pending_requests": pending_requests,
                "approved_requests": approved_requests,
                "rejected_requests": rejected_requests,
                "status_breakdown": status_breakdown,
                "channel_statistics": channel_stats,
                "recent_activity": {
                    "fsub_updates_24h": recent_fsub_updates,
                    "join_requests_24h": recent_requests
                }
            }
        except Exception as e:
            print(f"Error getting comprehensive fsub statistics: {e}")
            return {}

    async def get_user_activity_summary(self, user_id: int):
        try:
            fsub_statuses = await self.get_user_fsub_statuses(user_id)
            join_requests = []
            async for doc in self.request_sub.find({"user_id": user_id}):
                join_requests.append({
                    "channel_id": doc["channel_id"],
                    "status": doc["status"],
                    "submitted_at": doc["submitted_at"],
                    "last_updated": doc["last_updated"]
                })
            
            return {
                "user_id": user_id,
                "is_banned": await self.is_banned(user_id),
                "is_premium": await self.is_pro(user_id),
                "fsub_statuses": fsub_statuses,
                "join_request_history": join_requests,
                "total_channels_joined": len([s for s in fsub_statuses.values() if s == "joined"]),
                "total_requests_submitted": len(join_requests)
            }
        except Exception as e:
            print(f"Error getting user activity summary for {user_id}: {e}")
            return {}

    async def get_channel_activity_summary(self, channel_id: int):
        try:
            channel_users = await self.get_channel_users(channel_id)
            status_counts = {}
            async for doc in self.fsub_status.aggregate([
                {"$match": {"channel_id": channel_id}},
                {"$group": {"_id": "$status", "count": {"$sum": 1}}}
            ]):
                status_counts[doc["_id"]] = doc["count"]
            
            request_stats = {}
            async for doc in self.request_sub.aggregate([
                {"$match": {"channel_id": channel_id}},
                {"$group": {"_id": "$status", "count": {"$sum": 1}}}
            ]):
                request_stats[doc["_id"]] = doc["count"]
            
            week_ago = datetime.now() - timedelta(days=7)
            recent_joins = await self.fsub_status.count_documents({
                "channel_id": channel_id, "status": "joined", "last_updated": {"$gte": week_ago}
            })
            recent_requests = await self.request_sub.count_documents({
                "channel_id": channel_id, "submitted_at": {"$gte": week_ago}
            })
            
            return {
                "channel_id": channel_id,
                "total_users": len(channel_users),
                "status_breakdown": status_counts,
                "request_statistics": request_stats,
                "recent_activity_7d": {
                    "new_joins": recent_joins,
                    "new_requests": recent_requests
                }
            }
        except Exception as e:
            print(f"Error getting channel activity summary for {channel_id}: {e}")
            return {}

    async def bulk_update_user_statuses(self, updates: list):
        try:
            operations = []
            for update in updates:
                operations.append({
                    "updateOne": {
                        "filter": {"user_id": update["user_id"], "channel_id": update["channel_id"]},
                        "update": {"$set": {"status": update["status"], "last_updated": datetime.now()}},
                        "upsert": True
                    }
                })
            if operations:
                return await self.fsub_status.bulk_write(operations)
            return None
        except Exception as e:
            print(f"Error in bulk update user statuses: {e}")
            return None

    async def sync_channel_members(self, channel_id: int, current_members: list):
        try:
            stored_users = await self.get_channel_users(channel_id)
            users_to_add = set(current_members) - set(stored_users)
            users_to_remove = set(stored_users) - set(current_members)
            
            for user_id in users_to_add:
                await self.add_channel_user(channel_id, user_id)
                await self.update_fsub_status(user_id, channel_id, "joined")
            for user_id in users_to_remove:
                await self.remove_channel_user(channel_id, user_id)
                await self.update_fsub_status(user_id, channel_id, "left")
            
            return {"added": len(users_to_add), "removed": len(users_to_remove), "synced": True}
        except Exception as e:
            print(f"Error syncing channel members for {channel_id}: {e}")
            return {"synced": False, "error": str(e)}

    async def export_fsub_data(self, channel_id: int = None):
        try:
            export_data = {"export_timestamp": datetime.now().isoformat(), "fsub_statuses": [], "join_requests": []}
            filter_query = {"channel_id": channel_id} if channel_id else {}
            
            async for doc in self.fsub_status.find(filter_query):
                doc["_id"] = str(doc["_id"])
                if "last_updated" in doc:
                    doc["last_updated"] = doc["last_updated"].isoformat()
                export_data["fsub_statuses"].append(doc)
            
            async for doc in self.request_sub.find(filter_query):
                doc["_id"] = str(doc["_id"])
                if "submitted_at" in doc:
                    doc["submitted_at"] = doc["submitted_at"].isoformat()
                if "last_updated" in doc:
                    doc["last_updated"] = doc["last_updated"].isoformat()
                export_data["join_requests"].append(doc)
            return export_data
        except Exception as e:
            print(f"Error exporting fsub data: {e}")
            return None

    async def get_fsub_statistics(self):
        try:
            return {
                "fsub_status_records": await self.fsub_status.count_documents({}),
                "join_request_records": await self.request_sub.count_documents({}),
                "pending_requests": await self.request_sub.count_documents({"status": "pending"})
            }
        except Exception as e:
            print(f"Error getting fsub statistics: {e}")
            return {}

    # ✅ DB CHANNELS FUNCTIONS

    async def set_db_channels(self, db_channels_data: dict):
        await self.settings_data.update_one(
            {"_id": "db_channels"},
            {"$set": {"channels": db_channels_data}},
            upsert=True
        )

    async def get_db_channels(self) -> dict:
        data = await self.settings_data.find_one({"_id": "db_channels"})
        return data.get("channels", {}) if data else {}

    async def add_db_channel(self, channel_id: int, channel_data: dict):
        current_data = await self.get_db_channels()
        current_data[str(channel_id)] = channel_data
        await self.set_db_channels(current_data)

    async def remove_db_channel(self, channel_id: int):
        current_data = await self.get_db_channels()
        current_data.pop(str(channel_id), None)
        await self.set_db_channels(current_data)

    async def update_db_channel(self, channel_id: int, channel_data: dict):
        current_data = await self.get_db_channels()
        if str(channel_id) in current_data:
            current_data[str(channel_id)].update(channel_data)
            await self.set_db_channels(current_data)

    async def get_primary_db_channel(self) -> int:
        db_channels = await self.get_db_channels()
        for channel_id_str, channel_data in db_channels.items():
            if channel_data.get('is_primary', False):
                return int(channel_id_str)
        return None

    async def set_primary_db_channel(self, channel_id: int):
        db_channels = await self.get_db_channels()
        for ch_id, ch_data in db_channels.items():
            ch_data['is_primary'] = False
        if str(channel_id) in db_channels:
            db_channels[str(channel_id)]['is_primary'] = True
        await self.set_db_channels(db_channels)

    async def get_active_db_channels(self) -> dict:
        db_channels = await self.get_db_channels()
        return {k: v for k, v in db_channels.items() if v.get('is_active', True)}

    async def toggle_db_channel_status(self, channel_id: int):
        db_channels = await self.get_db_channels()
        if str(channel_id) in db_channels:
            current_status = db_channels[str(channel_id)].get('is_active', True)
            db_channels[str(channel_id)]['is_active'] = not current_status
            await self.set_db_channels(db_channels)
            return not current_status
        return None

    # ✅ BOT SETTINGS FUNCTIONS

    async def set_bot_settings(self, settings_data: dict):
        await self.settings_data.update_one(
            {"_id": "bot_settings"},
            {"$set": {"settings": settings_data}},
            upsert=True
        )

    async def get_bot_settings(self) -> dict:
        data = await self.settings_data.find_one({"_id": "bot_settings"})
        return data.get("settings", {}) if data else {}

    async def update_bot_setting(self, key: str, value):
        current_data = await self.get_bot_settings()
        current_data[key] = value
        await self.set_bot_settings(current_data)

    async def get_bot_setting(self, key: str, default=None):
        settings = await self.get_bot_settings()
        return settings.get(key, default)

    # ✅ MESSAGES SETTINGS FUNCTIONS

    async def set_messages_settings(self, messages_data: dict):
        await self.settings_data.update_one(
            {"_id": "messages_settings"},
            {"$set": {"messages": messages_data}},
            upsert=True
        )

    async def get_messages_settings(self) -> dict:
        data = await self.settings_data.find_one({"_id": "messages_settings"})
        return data.get("messages", {}) if data else {}

    async def update_message_setting(self, key: str, value: str):
        current_data = await self.get_messages_settings()
        current_data[key] = value
        await self.set_messages_settings(current_data)

    async def get_message_setting(self, key: str, default: str = ""):
        messages = await self.get_messages_settings()
        return messages.get(key, default)

    # ✅ ADMIN SETTINGS FUNCTIONS

    async def set_admins_list(self, admins_list: list):
        await self.settings_data.update_one(
            {"_id": "admins_list"},
            {"$set": {"admins": admins_list}},
            upsert=True
        )

    async def get_admins_list(self) -> list:
        data = await self.settings_data.find_one({"_id": "admins_list"})
        return data.get("admins", []) if data else []

    async def add_admin(self, admin_id: int):
        current_admins = await self.get_admins_list()
        if admin_id not in current_admins:
            current_admins.append(admin_id)
            await self.set_admins_list(current_admins)
            return True
        return False

    async def remove_admin(self, admin_id: int):
        current_admins = await self.get_admins_list()
        if admin_id in current_admins:
            current_admins.remove(admin_id)
            await self.set_admins_list(current_admins)
            return True
        return False

    # ✅ BATCH SETTINGS FUNCTIONS

    async def save_all_settings(self, bot_settings: dict, messages: dict, admins: list):
        try:
            await self.set_bot_settings(bot_settings)
            await self.set_messages_settings(messages)
            await self.set_admins_list(admins)
            return True
        except Exception as e:
            print(f"Error saving all settings: {e}")
            return False

    async def load_all_settings(self) -> dict:
        try:
            return {
                "bot_settings": await self.get_bot_settings(),
                "messages": await self.get_messages_settings(),
                "admins": await self.get_admins_list(),
                "shortner_settings": await self.get_shortner_settings()
            }
        except Exception as e:
            print(f"Error loading all settings: {e}")
            return {"bot_settings": {}, "messages": {}, "admins": [], "shortner_settings": {}}

    # 🔄 MEMORY INJECTION SYNCHRONIZER
    async def load_and_sync_messages(self, messages_dict: dict):
        try:
            db_messages = await self.get_messages_settings()
            if db_messages:
                for key, value in db_messages.items():
                    if value: 
                        messages_dict[key] = value
                print("⚡ [MongoDB] Custom Photos & Messages successfully synced into Memory!")
            else:
                await self.set_messages_settings(messages_dict)
                print("ℹ️ [MongoDB] Initialized default messages in Database.")
        except Exception as e:
            print(f"Error syncing messages with memory: {e}")

    # ✅ RANDOM PHOTOS POOL FUNCTIONS
    # NEW FEATURE: Har jagah (start, about, home, fsub) pe random photo
    # dikhane ke liye ek pool store karta hai MongoDB me.
    # Pool key format: "RANDOM_PHOTOS_<TYPE>"
    # Types: START, ABOUT, HOME, FSUB (sab alag alag pool)
    # Agar kisi type ka pool empty hai to us type ki single photo use hoti hai (fallback).

    async def get_random_photos(self, photo_type: str) -> list:
        """
        Ek specific type ka random photos pool fetch karo.
        photo_type: 'START', 'ABOUT', 'HOME', 'FSUB'
        Returns: list of file_id/url strings
        """
        key = f"RANDOM_PHOTOS_{photo_type.upper()}"
        data = await self.settings_data.find_one({"_id": key})
        return data.get("photos", []) if data else []

    async def add_random_photo(self, photo_type: str, file_id: str) -> bool:
        """
        Pool me ek naya photo add karo.
        Duplicate file_id add nahi hoga.
        Returns: True if added, False if already exists
        """
        key = f"RANDOM_PHOTOS_{photo_type.upper()}"
        existing = await self.get_random_photos(photo_type)
        if file_id in existing:
            return False
        existing.append(file_id)
        await self.settings_data.update_one(
            {"_id": key},
            {"$set": {"photos": existing}},
            upsert=True
        )
        return True

    async def remove_random_photo(self, photo_type: str, index: int) -> bool:
        """
        Pool se ek photo remove karo by index (1-based).
        Returns: True if removed, False if index out of range
        """
        key = f"RANDOM_PHOTOS_{photo_type.upper()}"
        existing = await self.get_random_photos(photo_type)
        # Convert to 0-based
        idx = index - 1
        if idx < 0 or idx >= len(existing):
            return False
        existing.pop(idx)
        await self.settings_data.update_one(
            {"_id": key},
            {"$set": {"photos": existing}},
            upsert=True
        )
        return True

    async def clear_random_photos(self, photo_type: str):
        """Pool ke saare photos clear karo."""
        key = f"RANDOM_PHOTOS_{photo_type.upper()}"
        await self.settings_data.update_one(
            {"_id": key},
            {"$set": {"photos": []}},
            upsert=True
        )

    # ✅ LAST-SHOWN PHOTO TRACKER (no-immediate-repeat ke liye)
    # Goal: random photo pool se photo pick karte waqt, pichli baar
    # jo photo dikhayi thi wahi dobara back-to-back na aaye — taaki
    # bot restart hone par bhi (jo frequently hota hai dev ke time)
    # ye "yaad" persist rahe, RAM ki tarah reset na ho.
    # Key format: "LAST_SHOWN_PHOTO_<TYPE>" — sirf ek chota string store
    # hota hai (current file_id), MongoDB load pe zero meaningful impact.

    async def get_last_shown_photo(self, photo_type: str) -> str:
        """Pichli baar is type ke liye jo photo dikhayi thi, wo file_id/url lao."""
        key = f"LAST_SHOWN_PHOTO_{photo_type.upper()}"
        data = await self.settings_data.find_one({"_id": key})
        return data.get("file_id", "") if data else ""

    async def set_last_shown_photo(self, photo_type: str, file_id: str):
        """Is type ke liye abhi jo photo dikhayi gayi, usko 'last shown' mark karo."""
        key = f"LAST_SHOWN_PHOTO_{photo_type.upper()}"
        await self.settings_data.update_one(
            {"_id": key},
            {"$set": {"file_id": file_id}},
            upsert=True
        )

    # ════════════════════════════════════════════════
    # ✅ PREMIUM HOOK SYSTEM — DAILY USAGE TRACKING
    # ════════════════════════════════════════════════
    # Har free user ka roz ka file-usage track karta hai.
    # Collection: settings_data, key format: "daily_usage_<user_id>"
    # Structure: { "count": int, "date": "YYYY-MM-DD" }
    # Date change hone par count automatically 0 se shuru ho jata hai
    # (kyunki purani date ka record match nahi karega).

    async def get_daily_usage(self, user_id: int) -> int:
        """
        User ka AAJ ka usage count lao.
        Agar last record purani date ka hai, to 0 return karo (auto-reset).
        """
        today = datetime.now().strftime("%Y-%m-%d")
        key = f"daily_usage_{user_id}"
        data = await self.settings_data.find_one({"_id": key})
        if not data:
            return 0
        if data.get("date") != today:
            return 0  # Purana din — count reset maano
        return data.get("count", 0)

    async def increment_daily_usage(self, user_id: int) -> int:
        """
        User ka usage count +1 karo (file deliver hone par call karo).
        Agar naya din hai, to count 1 se shuru hoga (auto-reset).
        Returns: naya count (increment ke baad)
        """
        today = datetime.now().strftime("%Y-%m-%d")
        key = f"daily_usage_{user_id}"
        current = await self.get_daily_usage(user_id)  # already date-aware hai
        new_count = current + 1
        await self.settings_data.update_one(
            {"_id": key},
            {"$set": {"count": new_count, "date": today}},
            upsert=True
        )
        return new_count

    async def reset_daily_usage(self, user_id: int):
        """Manually ek user ka usage reset karo (admin override ke liye)."""
        key = f"daily_usage_{user_id}"
        await self.settings_data.delete_one({"_id": key})

    async def get_daily_limit(self) -> int:
        """
        Free users ka daily file limit fetch karo (default 10).
        Admin isko settings se change kar sakta hai (bot_settings me).
        """
        return await self.get_bot_setting("free_daily_limit", default=10)

    async def set_daily_limit(self, limit: int):
        """Admin free users ka daily limit change kare."""
        await self.update_bot_setting("free_daily_limit", limit)

    async def get_free_wait_seconds(self) -> int:
        """Free users ka wait-timer (seconds) fetch karo (default 10)."""
        return await self.get_bot_setting("free_wait_seconds", default=10)

    async def set_free_wait_seconds(self, seconds: int):
        """Admin free users ka wait-timer change kare."""
        await self.update_bot_setting("free_wait_seconds", seconds)

    # ════════════════════════════════════════════════
    # ✅ PREMIUM HOOK SYSTEM — SOCIAL PROOF COUNT
    # ════════════════════════════════════════════════
    # "X users already premium le chuke hain" dikhane ke liye.
    # NOTE: Ye get_pros_list() jaisa hi real-time count hai (expired wale
    # exclude karta hai), bas ek dedicated alag method hai clarity ke liye.

    async def get_total_premium_count(self) -> int:
        """Total kitne ACTIVE premium users hain, abhi tak."""
        current_time = datetime.now()
        count = await self.premium_users.count_documents({
            '$or': [
                {'expiry_date': None},
                {'expiry_date': {'$exists': False}},
                {'expiry_date': {'$gt': current_time}}
            ]
        })
        return count

    async def get_all_time_premium_count(self) -> int:
        """
        Sab time ka total (expired bhi included) — agar tu 'X log ab tak
        le chuke hain' jaisa bigger number dikhana chahta hai (zyada impressive).
        """
        return await self.premium_users.count_documents({})

        # ════════════════════════════════════════════════
    # ✅ AUTO POST SYSTEM — POST CHANNELS FUNCTIONS
    # ════════════════════════════════════════════════
    # Structure: { "category_key": [ {channel_id, title}, ... ] }
    # category_key example: "ANIME", "MANHWA", "H_MANHWA", "MOVIES", "TVSHOWS", "TECH", "EDITING", "CUSTOM_xxx"

    async def get_post_channels(self) -> dict:
        """Saare post-channels (category-wise) fetch karo."""
        data = await self.settings_data.find_one({"_id": "post_channels"})
        return data.get("channels", {}) if data else {}

    async def set_post_channels(self, channels_data: dict):
        await self.settings_data.update_one(
            {"_id": "post_channels"},
            {"$set": {"channels": channels_data}},
            upsert=True
        )

    async def add_post_channel(self, category: str, channel_id: int, title: str = "") -> bool:
        """
        Category me ek naya channel add karo.
        Returns: True if added, False if already exists
        """
        category = category.upper()
        data = await self.get_post_channels()
        channel_list = data.get(category, [])
        if any(ch["channel_id"] == channel_id for ch in channel_list):
            return False
        channel_list.append({"channel_id": channel_id, "title": title})
        data[category] = channel_list
        await self.set_post_channels(data)
        return True

    async def remove_post_channel(self, category: str, channel_id: int) -> bool:
        """Category se ek channel remove karo."""
        category = category.upper()
        data = await self.get_post_channels()
        channel_list = data.get(category, [])
        new_list = [ch for ch in channel_list if ch["channel_id"] != channel_id]
        if len(new_list) == len(channel_list):
            return False
        data[category] = new_list
        await self.set_post_channels(data)
        return True

    async def get_category_channels(self, category: str) -> list:
        """Ek category ke saare channels (list of dicts: channel_id, title) lao."""
        data = await self.get_post_channels()
        return data.get(category.upper(), [])

    async def get_all_categories(self) -> list:
        """Saari categories jo abhi configured hain, unke names lao."""
        data = await self.get_post_channels()
        return list(data.keys())

    # ════════════════════════════════════════════════
    # ✅ AUTO POST SYSTEM — TEMPLATES (BANNER + CAPTION)
    # ════════════════════════════════════════════════
    # Structure per category: { "banner_file_id": str, "caption_format": str }

    async def set_post_template(self, category: str, banner_file_id: str = None, caption_format: str = None):
        """
        Ek category ka template set/update karo.
        Sirf jo field di gayi hai wahi update hogi, baaki untouched rahegi.
        """
        category = category.upper()
        key = f"post_template_{category}"
        update_fields = {}
        if banner_file_id is not None:
            update_fields["banner_file_id"] = banner_file_id
        if caption_format is not None:
            update_fields["caption_format"] = caption_format
        if not update_fields:
            return
        await self.settings_data.update_one(
            {"_id": key},
            {"$set": update_fields},
            upsert=True
        )

    async def get_post_template(self, category: str) -> dict:
        """
        Ek category ka template fetch karo.
        Returns: {"banner_file_id": str|None, "caption_format": str|None}
        """
        category = category.upper()
        key = f"post_template_{category}"
        data = await self.settings_data.find_one({"_id": key})
        if not data:
            return {"banner_file_id": None, "caption_format": None}
        return {
            "banner_file_id": data.get("banner_file_id"),
            "caption_format": data.get("caption_format")
        }

    async def delete_post_template(self, category: str):
        """Ek category ka template DB se delete karo (reset)."""
        category = category.upper()
        key = f"post_template_{category}"
        await self.settings_data.delete_one({"_id": key})

    # ════════════════════════════════════════════════
    # ✅ AUTO POST SYSTEM — PER-CATEGORY POST SETTINGS
    # ════════════════════════════════════════════════
    # Structure per category: { "notify": bool, "protected": bool, "formatting": bool }

    DEFAULT_POST_SETTINGS = {"notify": True, "protected": False, "formatting": True}

    async def get_post_settings(self, category: str) -> dict:
        """Ek category ke post-settings (notify/protected/formatting) lao."""
        category = category.upper()
        key = f"post_settings_{category}"
        data = await self.settings_data.find_one({"_id": key})
        settings = data.get("settings", {}) if data else {}
        # ✅ Defaults ke saath merge karo taaki missing keys na aaye
        merged = self.DEFAULT_POST_SETTINGS.copy()
        merged.update(settings)
        return merged

    async def set_post_setting(self, category: str, key_name: str, value):
        """Ek single post-setting update karo (e.g. notify=True)."""
        category = category.upper()
        key = f"post_settings_{category}"
        current = await self.get_post_settings(category)
        current[key_name] = value
        await self.settings_data.update_one(
            {"_id": key},
            {"$set": {"settings": current}},
            upsert=True
        )

    async def toggle_post_setting(self, category: str, key_name: str) -> bool:
        """Ek boolean post-setting toggle karo, naya value return karo."""
        current = await self.get_post_settings(category)
        new_value = not current.get(key_name, False)
        await self.set_post_setting(category, key_name, new_value)
        return new_value

    # ════════════════════════════════════════════════
    # ✅ AUTO POST SYSTEM — RECENT BATCH (LAST STORED FILE/BATCH)
    # ════════════════════════════════════════════════
    # Jab admin DB channel me file/batch store kare, ye us batch ka
    # data temporarily yaha store karta hai jab tak admin post na kar de.
    # Structure: { batch_id: { file_ids: [...], category, channels, meta..., created_at } }

    async def save_recent_batch(self, batch_id: str, batch_data: dict) -> bool:
        """
        Naya recent batch save karo (ya existing overwrite karo).
        batch_data me jo bhi chahiye daal sakte ho: file_ids, message_ids,
        category, title, status, episodes, quality, audio, genres, synopsis, etc.
        """
        try:
            batch_data["created_at"] = datetime.now()
            await self.settings_data.update_one(
                {"_id": f"recent_batch_{batch_id}"},
                {"$set": batch_data},
                upsert=True
            )
            return True
        except Exception as e:
            print(f"Error saving recent batch {batch_id}: {e}")
            return False

    async def get_recent_batch(self, batch_id: str) -> dict:
        """Ek specific batch ka data fetch karo."""
        data = await self.settings_data.find_one({"_id": f"recent_batch_{batch_id}"})
        if data:
            data.pop("_id", None)
        return data or {}

    async def update_recent_batch(self, batch_id: str, update_fields: dict) -> bool:
        """Existing batch me kuch fields update karo (e.g. category select hone par)."""
        try:
            await self.settings_data.update_one(
                {"_id": f"recent_batch_{batch_id}"},
                {"$set": update_fields},
                upsert=True
            )
            return True
        except Exception as e:
            print(f"Error updating recent batch {batch_id}: {e}")
            return False

    async def delete_recent_batch(self, batch_id: str):
        """Batch process ho jaane ke baad use DB se clean karo."""
        await self.settings_data.delete_one({"_id": f"recent_batch_{batch_id}"})

    async def get_all_pending_batches(self) -> list:
        """
        Saare pending batches lao (jinka 'status' abhi tak 'posted' nahi hai).
        Useful for cleanup ya admin ko reminder dene ke liye.
        """
        cursor = self.settings_data.find({
            "_id": {"$regex": "^recent_batch_"},
            "status": {"$ne": "posted"}
        })
        batches = []
        async for doc in cursor:
            doc["batch_id"] = doc["_id"].replace("recent_batch_", "")
            doc.pop("_id", None)
            batches.append(doc)
        return batches

    async def clear_old_batches(self, hours: int = 48):
        """Purane unprocessed batches clean karo (default 48 ghante se purane)."""
        cutoff = datetime.now() - timedelta(hours=hours)
        await self.settings_data.delete_many({
            "_id": {"$regex": "^recent_batch_"},
            "created_at": {"$lt": cutoff}
        })

    # ════════════════════════════════════════════════
    # ✅ REFER & EARN SYSTEM
    # ════════════════════════════════════════════════

    async def get_refer_data(self, user_id: int) -> dict:
        """User ka referral data lao — credits, count, referred_by."""
        data = await self.settings_data.find_one({"_id": f"refer_{user_id}"})
        if not data:
            return {"credits": 0, "referral_count": 0, "referred_by": None}
        return {
            "credits": data.get("credits", 0),
            "referral_count": data.get("referral_count", 0),
            "referred_by": data.get("referred_by", None)
        }

    async def add_referral(self, referrer_id: int, new_user_id: int, credits: int = 20) -> bool:
        """
        Naya user referrer ke through aaya — referrer ko credits do.
        Returns: True if credited, False if already referred / self-refer
        """
        if referrer_id == new_user_id:
            return False
        new_user_data = await self.settings_data.find_one({"_id": f"refer_{new_user_id}"})
        if new_user_data and new_user_data.get("referred_by"):
            return False
        # New user ka referred_by set karo
        await self.settings_data.update_one(
            {"_id": f"refer_{new_user_id}"},
            {"$set": {"referred_by": referrer_id}},
            upsert=True
        )
        # Referrer ko credits do
        referrer_data = await self.get_refer_data(referrer_id)
        await self.settings_data.update_one(
            {"_id": f"refer_{referrer_id}"},
            {"$set": {
                "credits": referrer_data["credits"] + credits,
                "referral_count": referrer_data["referral_count"] + 1
            }},
            upsert=True
        )
        return True

    async def get_refer_credits(self, user_id: int) -> int:
        """User ke abhi kitne credits hain."""
        data = await self.get_refer_data(user_id)
        return data["credits"]

    async def use_refer_credit(self, user_id: int) -> bool:
        """
        Ek credit use karo (file deliver hone par).
        Returns: True if credit tha aur use ho gaya, False if credits 0 hain
        """
        data = await self.get_refer_data(user_id)
        if data["credits"] <= 0:
            return False
        await self.settings_data.update_one(
            {"_id": f"refer_{user_id}"},
            {"$set": {"credits": data["credits"] - 1}},
            upsert=True
        )
        return True 

    # ════════════════════════════════════════════════
# ✅ AUTO POST SYSTEM — EDIT FEATURE (POSTED MESSAGE TRACKING)
# ════════════════════════════════════════════════
# Jab batch post hoti hai, har channel ka message_id save karna hai
# is batch-document ke andar (recent_batch_<id> me hi, naya collection nahi).
# Saath hi ek REVERSE LOOKUP banayenge: channel_id+message_id -> batch_id
# taaki jab admin channel se post FORWARD kare bot ko, hum turant
# pata laga sakein ki ye kis batch ka hissa thi (edit ke liye).
#
# Ye 3 methods apni MongoDB class ke END me (existing methods ke
# saath, indentation match karke) paste kar dena.

    async def save_posted_message_ids(self, batch_id: str, channel_message_map: dict) -> bool:
        """
        Batch successfully post hone ke baad, har channel ka message_id
        save karo isi batch-document me.
        channel_message_map example: { "-1001234567890": 452, "-1009876543210": 118 }
        (keys string honi chahiye kyunki Mongo dict keys string maangta hai)

        Saath hi REVERSE LOOKUP entries banao taaki forward/reply se
        turant batch_id mil jaye.
        """
        try:
            await self.settings_data.update_one(
                {"_id": f"recent_batch_{batch_id}"},
                {"$set": {"posted_messages": channel_message_map}},
                upsert=True
            )
            # Reverse lookup — har channel:message_id ke liye ek chhota record
            for channel_id_str, message_id in channel_message_map.items():
                lookup_key = f"posted_lookup_{channel_id_str}_{message_id}"
                await self.settings_data.update_one(
                    {"_id": lookup_key},
                    {"$set": {"batch_id": batch_id}},
                    upsert=True
                )
            return True
        except Exception as e:
            print(f"Error saving posted message ids for batch {batch_id}: {e}")
            return False

    async def get_batch_id_by_message(self, channel_id: int, message_id: int) -> str:
        """
        Forward/reply trigger ke liye — channel_id + message_id se
        batch_id reverse-lookup karo. Agar nahi mila to None.
        """
        lookup_key = f"posted_lookup_{channel_id}_{message_id}"
        data = await self.settings_data.find_one({"_id": lookup_key})
        return data.get("batch_id") if data else None

    async def get_posted_message_id(self, batch_id: str, channel_id: int) -> int:
        """
        Ek batch ke andar, specific channel ka message_id nikalo
        (edit_message_caption/edit_message_media call karne ke liye chahiye).
        """
        batch = await self.get_recent_batch(batch_id)
        posted = batch.get("posted_messages", {})
        return posted.get(str(channel_id))   

    # ════════════════════════════════════════════════
# ✅ AUTO POST SYSTEM — MANAGE POSTS (LIST/BROWSE FEATURE)
# ════════════════════════════════════════════════
# Ye method ek category ke "posted" status wale batches ko
# paginated tareeke se deta hai — sabse naya pehle (newest first).
#
# Ye method apni MongoDB class ke END me (existing methods ke
# saath, same indentation) paste kar dena.

    async def get_posted_batches_by_category(self, category: str, skip: int = 0, limit: int = 10) -> list:
        """
        Ek category ke 'posted' batches lao, newest first, paginated.
        skip — kitne skip karne hain (pagination/load-more ke liye)
        limit — kitne is page me chahiye (default 10)

        Returns: list of dicts, har dict me 'batch_id' bhi included hai.
        """
        category = category.upper()
        cursor = self.settings_data.find({
            "_id": {"$regex": "^recent_batch_"},
            "status": "posted",
            "category": category
        }).sort("created_at", -1).skip(skip).limit(limit)

        batches = []
        async for doc in cursor:
            doc["batch_id"] = doc["_id"].replace("recent_batch_", "")
            doc.pop("_id", None)
            batches.append(doc)
        return batches

    async def count_posted_batches_by_category(self, category: str) -> int:
        """Ek category me total kitne posted batches hain (Load More button dikhana hai ya nahi, ye decide karne ke liye)."""
        category = category.upper()
        return await self.settings_data.count_documents({
            "_id": {"$regex": "^recent_batch_"},
            "status": "posted",
            "category": category
        })    