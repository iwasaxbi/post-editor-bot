from pyrogram import Client, filters
from pyrogram.raw.types import MessageActionPinMessage
from pyrogram.errors import FloodWait, UserIsBlocked, InputUserDeactivated, UserNotParticipant, Forbidden, PeerIdInvalid, ChatAdminRequired
import asyncio

#===============================================================#

@Client.on_message(filters.command('users'))
async def user_count(client, message):
    if not message.from_user.id in client.admins:
        return await client.send_message(message.from_user.id, client.reply_text)
    total_users = await client.mongodb.full_userbase()
    await message.reply(f"**{len(total_users)} Users are using this bot currently!**")

#===============================================================#

@Client.on_message(filters.private & filters.command('broadcast'))
async def send_text(client, message):
    admin_ids = client.admins
    user_id = message.from_user.id
    if user_id in admin_ids:
        
        if message.reply_to_message:
            query = await client.mongodb.full_userbase()
            broadcast_msg = message.reply_to_message
            total = 0
            successful = 0
            blocked = 0
            deleted = 0
            unsuccessful = 0
            
            pls_wait = await message.reply("<blockquote><i>Broadcasting Message.. This will Take Some Time</i></blockquote>")
            for chat_id in query:
                try:
                    await broadcast_msg.copy(chat_id)
                    successful += 1
                except FloodWait as e:
                    # Telegram ne bola itna wait karo, uske baad retry karo (max 1 retry, taaki ek user ke liye loop hamesha na phase)
                    await asyncio.sleep(e.x)
                    try:
                        await broadcast_msg.copy(chat_id)
                        successful += 1
                    except Exception as e2:
                        print(f"Failed to send message to {chat_id} after FloodWait retry: {e2}")
                        unsuccessful += 1
                except UserIsBlocked:
                    await client.mongodb.del_user(chat_id)
                    blocked += 1
                except InputUserDeactivated:
                    await client.mongodb.del_user(chat_id)
                    deleted += 1
                except (Forbidden, PeerIdInvalid, ChatAdminRequired):
                    await client.mongodb.del_user(chat_id)
                    unsuccessful += 1
                except Exception as e:
                    print(f"Failed to send message to {chat_id}: {e}")
                    unsuccessful += 1
                total += 1
                # Proactive throttle: Telegram ki per-chat/global limit se pehle hi thoda ruk jao,
                # taaki FloodWait trigger hi na ho (reactive catch sirf safety net rahe)
                await asyncio.sleep(0.07)

                # Har 20 users ke baad progress update (rate limit ke bina, sirf edit)
                if total % 20 == 0:
                    try:
                        await pls_wait.edit(
                            f"<blockquote><i>Broadcasting... {total} processed, {successful} sent</i></blockquote>"
                        )
                    except Exception:
                        pass
            
            status = f"""<blockquote><b><u>Broadcast Completed</u></b></blockquote>
    <blockquote expandable><b>Total Users :</b> <code>{total}</code>
    <b>Successful :</b> <code>{successful}</code>
    <b>Blocked Users :</b> <code>{blocked}</code>
    <b>Deleted Accounts :</b> <code>{deleted}</code>
    <b>Unsuccessful :</b> <code>{unsuccessful}</code><blockquote>"""
            
            return await pls_wait.edit(status)
    
        else:
            msg = await message.reply(f"Use This Command As A Reply To Any Telegram Message Without Any Spaces.")
            await asyncio.sleep(8)
            await msg.delete()

#===============================================================#

@Client.on_message(filters.private & filters.command('pbroadcast'))
async def pin_bdcst_text(client, message):
    admin_ids = client.admins
    user_id = message.from_user.id
    if user_id in admin_ids:
        if message.reply_to_message:
            query = await client.mongodb.full_userbase()
            broadcast_msg = message.reply_to_message
            total = 0
            successful = 0
            blocked = 0
            deleted = 0
            unsuccessful = 0
    
            pls_wait = await message.reply("<blockquote><i>Broadcasting Message.. This will Take Some Time</i></blockquote>")
            
            for chat_id in query:
                try:
                    # Send the message and capture the result
                    sent_msg = await broadcast_msg.copy(chat_id)
                    successful += 1
    
                    # Pin the sent message immediately after broadcasting
                    await client.pin_chat_message(chat_id=chat_id, message_id=sent_msg.id, both_sides=True)
                except FloodWait as e:
                    # Telegram ne bola itna wait karo, uske baad retry karo (max 1 retry)
                    await asyncio.sleep(e.x)
                    try:
                        sent_msg = await broadcast_msg.copy(chat_id)
                        successful += 1
                        await client.pin_chat_message(chat_id=chat_id, message_id=sent_msg.id, both_sides=True)
                    except Exception as e2:
                        print(f"Failed to send/pin message to {chat_id} after FloodWait retry: {e2}")
                        unsuccessful += 1
                except UserIsBlocked:
                    await client.mongodb.del_user(chat_id)
                    blocked += 1
                except InputUserDeactivated:
                    await client.mongodb.del_user(chat_id)
                    deleted += 1
                except (Forbidden, PeerIdInvalid, ChatAdminRequired):
                    await client.mongodb.del_user(chat_id)
                    unsuccessful += 1
                except Exception as e:
                    print(f"Failed to send message to {chat_id}: {e}")
                    unsuccessful += 1
                total += 1
                # Proactive throttle taaki FloodWait trigger hi na ho
                await asyncio.sleep(0.07)

                if total % 20 == 0:
                    try:
                        await pls_wait.edit(
                            f"<blockquote><i>Broadcasting... {total} processed, {successful} sent</i></blockquote>"
                        )
                    except Exception:
                        pass
    
            status = f"""<blockquote><b><u>Broadcast Completed</u></b></blockquote>
    <b>Total Users :</b> <code>{total}</code>
    <b>Successful :</b> <code>{successful}</code>
    <b>Blocked Users :</b> <code>{blocked}</code>
    <b>Deleted Accounts :</b> <code>{deleted}</code>
    <b>Unsuccessful :</b> <code>{unsuccessful}</code>"""
    
            return await pls_wait.edit(status)
    
        else:
            msg = await message.reply("Use This Command As A Reply To Any Telegram Message Without Any Spaces.")
            await asyncio.sleep(8)
            await msg.delete()
