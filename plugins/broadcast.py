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
            broadcast_msg = message.reply_to_message
            src_chat_id = broadcast_msg.chat.id
            src_msg_id = broadcast_msg.id

            # Agar pichla broadcast isi message ke liye adhoora reh gaya tha (bot crash/restart),
            # toh sirf bache hue users ko bhejo — poora dubara nahi.
            progress = await client.mongodb.get_broadcast_progress(src_chat_id, src_msg_id)
            if progress:
                all_users = set(await client.mongodb.full_userbase())
                done_users = set(progress.get("done_ids", []))
                query = list(all_users - done_users)
                successful = progress.get("successful", 0)
                blocked = progress.get("blocked", 0)
                deleted = progress.get("deleted", 0)
                unsuccessful = progress.get("unsuccessful", 0)
                resume_note = f"<i>Resuming previous broadcast — {len(query)} users left.</i>\n\n"
            else:
                query = await client.mongodb.full_userbase()
                successful = blocked = deleted = unsuccessful = 0
                resume_note = ""

            total = successful + blocked + deleted + unsuccessful

            pls_wait = await message.reply(f"<blockquote><i>{resume_note}Broadcasting Message.. This will Take Some Time</i></blockquote>")
            failed_ids = list(progress.get("failed_ids", [])) if progress else []
            done_ids = list(progress.get("done_ids", [])) if progress else []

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
                        failed_ids.append(chat_id)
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
                    failed_ids.append(chat_id)
                total += 1
                done_ids.append(chat_id)
                # Proactive throttle: Telegram ki per-chat/global limit se pehle hi thoda ruk jao,
                # taaki FloodWait trigger hi na ho (reactive catch sirf safety net rahe)
                await asyncio.sleep(0.07)

                # Har 20 users ke baad progress DB me save (resume ke liye) + status update
                if total % 20 == 0:
                    await client.mongodb.save_broadcast_progress(
                        src_chat_id, src_msg_id, done_ids, failed_ids,
                        successful, blocked, deleted, unsuccessful
                    )
                    try:
                        await pls_wait.edit(
                            f"<blockquote><i>Broadcasting... {total} processed, {successful} sent</i></blockquote>"
                        )
                    except Exception:
                        pass

            # Broadcast poora ho gaya — progress clear karo, failed list retry ke liye save karo
            await client.mongodb.clear_broadcast_progress(src_chat_id, src_msg_id)
            await client.mongodb.save_failed_broadcast(failed_ids, src_chat_id, src_msg_id)

            retry_note = (
                f"\n\n<i>Use /retrybroadcast to resend to the {len(failed_ids)} failed users.</i>"
                if failed_ids else ""
            )
            status = f"""<blockquote><b><u>Broadcast Completed</u></b></blockquote>
    <blockquote expandable><b>Total Users :</b> <code>{total}</code>
    <b>Successful :</b> <code>{successful}</code>
    <b>Blocked Users :</b> <code>{blocked}</code>
    <b>Deleted Accounts :</b> <code>{deleted}</code>
    <b>Unsuccessful :</b> <code>{unsuccessful}</code><blockquote>{retry_note}"""
            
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
            
            failed_ids = []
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
                        failed_ids.append(chat_id)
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
                    failed_ids.append(chat_id)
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

            await client.mongodb.save_failed_broadcast(
                failed_ids, message.reply_to_message.chat.id, message.reply_to_message.id
            )

            retry_note = (
                f"\n\n<i>Use /retrybroadcast to resend to the {len(failed_ids)} failed users.</i>"
                if failed_ids else ""
            )
            status = f"""<blockquote><b><u>Broadcast Completed</u></b></blockquote>
    <b>Total Users :</b> <code>{total}</code>
    <b>Successful :</b> <code>{successful}</code>
    <b>Blocked Users :</b> <code>{blocked}</code>
    <b>Deleted Accounts :</b> <code>{deleted}</code>
    <b>Unsuccessful :</b> <code>{unsuccessful}</code>{retry_note}"""
    
            return await pls_wait.edit(status)
    
        else:
            msg = await message.reply("Use This Command As A Reply To Any Telegram Message Without Any Spaces.")
            await asyncio.sleep(8)
            await msg.delete()

#===============================================================#

@Client.on_message(filters.private & filters.command('retrybroadcast'))
async def retry_broadcast(client, message):
    """
    Pichle broadcast me jo users ko message nahi pahuncha (generic errors ki wajah se,
    blocked/deleted users ke alawa), unhi ko dubara bhejta hai. Blocked/deleted users
    already DB se hat chuke hote hain, isliye wo yahan dubara try nahi honge.
    """
    admin_ids = client.admins
    user_id = message.from_user.id
    if user_id not in admin_ids:
        return

    failed_data = await client.mongodb.get_failed_broadcast()
    if not failed_data or not failed_data.get("user_ids"):
        return await message.reply("<blockquote><i>No failed users to retry. Run /broadcast first.</i></blockquote>")

    user_ids = failed_data["user_ids"]
    source_chat_id = failed_data["source_chat_id"]
    source_msg_id = failed_data["source_msg_id"]

    try:
        broadcast_msg = await client.get_messages(source_chat_id, source_msg_id)
    except Exception as e:
        return await message.reply(f"<blockquote><i>Couldn't fetch the original broadcast message: {e}</i></blockquote>")

    total = 0
    successful = 0
    blocked = 0
    deleted = 0
    unsuccessful = 0
    still_failed_ids = []

    pls_wait = await message.reply(f"<blockquote><i>Retrying broadcast to {len(user_ids)} failed users..</i></blockquote>")

    for chat_id in user_ids:
        try:
            await broadcast_msg.copy(chat_id)
            successful += 1
        except FloodWait as e:
            await asyncio.sleep(e.x)
            try:
                await broadcast_msg.copy(chat_id)
                successful += 1
            except Exception as e2:
                print(f"Retry failed for {chat_id} after FloodWait: {e2}")
                unsuccessful += 1
                still_failed_ids.append(chat_id)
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
            print(f"Retry failed for {chat_id}: {e}")
            unsuccessful += 1
            still_failed_ids.append(chat_id)
        total += 1
        await asyncio.sleep(0.07)

        if total % 20 == 0:
            try:
                await pls_wait.edit(
                    f"<blockquote><i>Retrying... {total}/{len(user_ids)} processed, {successful} sent</i></blockquote>"
                )
            except Exception:
                pass

    # List update karo — jo abhi bhi fail hue sirf wahi reh jayen
    await client.mongodb.save_failed_broadcast(still_failed_ids, source_chat_id, source_msg_id)

    status = f"""<blockquote><b><u>Retry Broadcast Completed</u></b></blockquote>
<blockquote expandable><b>Retried :</b> <code>{total}</code>
<b>Successful :</b> <code>{successful}</code>
<b>Blocked Users :</b> <code>{blocked}</code>
<b>Deleted Accounts :</b> <code>{deleted}</code>
<b>Still Unsuccessful :</b> <code>{unsuccessful}</code></blockquote>"""

    return await pls_wait.edit(status)
