from pyrogram import Client, filters
from pyrogram.raw.types import MessageActionPinMessage
from pyrogram.errors import FloodWait, UserIsBlocked, InputUserDeactivated, UserNotParticipant, Forbidden, PeerIdInvalid, ChatAdminRequired
from pyrogram.types import InlineKeyboardMarkup, InlineKeyboardButton
import asyncio
import aiohttp

#===============================================================#

def parse_broadcast_buttons(text: str) -> InlineKeyboardMarkup | None:
    """
    /broadcast command ke baad ki lines se buttons banata hai.
    Format:
        Button Text - https://link.com          -> ek button, ek row
        Text1 | Text2 - https://l1.com | https://l2.com  -> do buttons, same row
    Har line = ek row. Agar koi valid line nahi mili, None return karta hai
    (matlab bina buttons ke normal broadcast hoga).
    """
    if not text:
        return None

    lines = [ln.strip() for ln in text.strip().split("\n") if ln.strip()]
    rows = []

    for line in lines:
        if " - " not in line:
            continue  # invalid line, skip karo (crash mat karo)

        label_part, url_part = line.rsplit(" - ", 1)
        labels = [l.strip() for l in label_part.split("|") if l.strip()]
        urls = [u.strip() for u in url_part.split("|") if u.strip()]

        if not labels or not urls or len(labels) != len(urls):
            continue  # mismatch, skip karo

        row = []
        for label, url in zip(labels, urls):
            if not (url.startswith("http://") or url.startswith("https://") or url.startswith("tg://")):
                continue  # invalid url, skip is button ko
            row.append(InlineKeyboardButton(label, url=url))

        if row:
            rows.append(row)

    return InlineKeyboardMarkup(rows) if rows else None

#===============================================================#
# BOT API FALLBACK — PEER_ID_INVALID fix
# Pyrogram ko jab kisi user ka access_hash yaad nahi hota (Render restart ke baad session
# file saaf ho jaati hai), tab wo PEER_ID_INVALID deta hai. Telegram ka seedha Bot API
# (copyMessage) sirf chat_id se kaam karta hai, isliye sirf usi failure pe ye fallback lagta hai.
# Return: "ok" | "blocked" | "deactivated" | "failed"
#===============================================================#

async def _botapi_copy(client, chat_id, from_chat_id, message_id, reply_markup=None, pin=False):
    base = f"https://api.telegram.org/bot{client.bot_token}"
    payload = {"chat_id": chat_id, "from_chat_id": from_chat_id, "message_id": message_id}
    if reply_markup is not None:
        try:
            payload["reply_markup"] = {
                "inline_keyboard": [
                    [{"text": b.text, "url": b.url} for b in row]
                    for row in reply_markup.inline_keyboard
                ]
            }
        except Exception:
            pass  # buttons convert na ho paaye toh bhi message bina buttons ke chala jaye
    try:
        timeout = aiohttp.ClientTimeout(total=20)
        async with aiohttp.ClientSession(timeout=timeout) as session:
            for attempt in range(2):
                async with session.post(f"{base}/copyMessage", json=payload) as resp:
                    data = await resp.json()
                if data.get("ok"):
                    if pin:
                        try:
                            new_id = data["result"]["message_id"]
                            async with session.post(f"{base}/pinChatMessage", json={"chat_id": chat_id, "message_id": new_id}) as pin_resp:
                                await pin_resp.read()
                        except Exception:
                            pass  # pin best-effort hai, message already bhej diya gaya
                    return "ok"
                code = data.get("error_code")
                desc = (data.get("description") or "").lower()
                if code == 429 and attempt == 0:
                    await asyncio.sleep(int(data.get("parameters", {}).get("retry_after", 1)) + 1)
                    continue
                if "blocked" in desc:
                    return "blocked"
                if "deactivated" in desc:
                    return "deactivated"
                if "chat not found" in desc:
                    # user ne bot ko kabhi start hi nahi kiya (jaise sirf channel join request bheji)
                    return "not_started"
                print(f"[broadcast] Bot API fallback failed for {chat_id}: {code} {desc}")
                return "failed"
    except Exception as e:
        # exception ka text print nahi karte (URL me bot token ho sakta hai) — sirf type
        print(f"[broadcast] Bot API fallback error for {chat_id}: {type(e).__name__}")
    return "failed"

#===============================================================#

@Client.on_message(filters.command('users'))
async def user_count(client, message):
    if not message.from_user.id in client.admins:
        return await client.send_message(message.from_user.id, client.reply_text)
    counts = await client.mongodb.get_user_counts()
    await message.reply(
        f"**{counts['total']} Users in database**\n\n"
        f"✅ Active: `{counts['active']}`\n"
        f"🚫 Blocked/Deleted: `{counts['inactive'] - counts['not_started']}`\n"
        f"👻 Never started bot: `{counts['not_started']}`"
    )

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

            # /broadcast ke baad jo bhi text hai, usse buttons banao (agar valid format hai)
            buttons_text = message.text.split(None, 1)[1] if len(message.text.split(None, 1)) > 1 else ""
            reply_markup = parse_broadcast_buttons(buttons_text)

            # Agar pichla broadcast isi message ke liye adhoora reh gaya tha (bot crash/restart),
            # toh sirf bache hue users ko bhejo — poora dubara nahi.
            progress = await client.mongodb.get_broadcast_progress(src_chat_id, src_msg_id)
            if progress:
                all_users = set(await client.mongodb.active_userbase())
                done_users = set(progress.get("done_ids", []))
                query = list(all_users - done_users)
                successful = progress.get("successful", 0)
                blocked = progress.get("blocked", 0)
                deleted = progress.get("deleted", 0)
                unsuccessful = progress.get("unsuccessful", 0)
                resume_note = f"<i>Resuming previous broadcast — {len(query)} users left.</i>\n\n"
            else:
                query = await client.mongodb.active_userbase()
                successful = blocked = deleted = unsuccessful = 0
                resume_note = ""

            total = successful + blocked + deleted + unsuccessful
            not_started = 0

            pls_wait = await message.reply(f"<blockquote><i>{resume_note}Broadcasting Message.. This will Take Some Time</i></blockquote>")
            failed_ids = list(progress.get("failed_ids", [])) if progress else []
            done_ids = list(progress.get("done_ids", [])) if progress else []

            for chat_id in query:
                try:
                    await broadcast_msg.copy(chat_id, reply_markup=reply_markup)
                    successful += 1
                except FloodWait as e:
                    # Telegram ne bola itna wait karo, uske baad retry karo (max 1 retry, taaki ek user ke liye loop hamesha na phase)
                    await asyncio.sleep(e.x)
                    try:
                        await broadcast_msg.copy(chat_id, reply_markup=reply_markup)
                        successful += 1
                    except Exception as e2:
                        print(f"Failed to send message to {chat_id} after FloodWait retry: {e2}")
                        unsuccessful += 1
                        failed_ids.append(chat_id)
                except UserIsBlocked:
                    await client.mongodb.mark_inactive(chat_id)
                    blocked += 1
                except InputUserDeactivated:
                    await client.mongodb.mark_inactive(chat_id)
                    deleted += 1
                except (Forbidden, PeerIdInvalid, ChatAdminRequired) as e:
                    # FIX: pehle yahan user ko DB se turant delete kar diya jaata tha,
                    # lekin ye errors hamesha permanent "user gone" nahi hote (temporary
                    # Telegram-side issue bhi ho sakta hai). Ab delete NAHI karte —
                    # sirf unsuccessful count karke retry list me daal dete hain, taaki
                    # genuine active users galti se userbase se na hat jayen.
                    print(f"Forbidden/PeerIdInvalid/ChatAdminRequired for {chat_id}: {e}")
                    if isinstance(e, PeerIdInvalid):
                        # FALLBACK: Pyrogram peer cache khaali hai -> Bot API se bhejo
                        _res = await _botapi_copy(client, chat_id, broadcast_msg.chat.id, broadcast_msg.id, reply_markup, pin=False)
                        if _res == "ok":
                            successful += 1
                        elif _res == "blocked":
                            await client.mongodb.mark_inactive(chat_id)
                            blocked += 1
                        elif _res == "deactivated":
                            await client.mongodb.mark_inactive(chat_id)
                            deleted += 1
                        elif _res == "not_started":
                            await client.mongodb.mark_inactive(chat_id, "not_started")
                            not_started += 1
                        else:
                            unsuccessful += 1
                            failed_ids.append(chat_id)
                    else:
                        unsuccessful += 1
                        failed_ids.append(chat_id)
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
            await client.mongodb.save_failed_broadcast(failed_ids, src_chat_id, src_msg_id, buttons_text)

            retry_note = (
                f"\n\n<i>Use /retrybroadcast to resend to the {len(failed_ids)} failed users.</i>"
                if failed_ids else ""
            )
            status = f"""<blockquote><b><u>Broadcast Completed</u></b></blockquote>
    <blockquote expandable><b>Total Users :</b> <code>{total}</code>
    <b>Successful :</b> <code>{successful}</code>
    <b>Blocked Users :</b> <code>{blocked}</code>
    <b>Deleted Accounts :</b> <code>{deleted}</code>
    <b>Never Started Bot :</b> <code>{not_started}</code>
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
            query = await client.mongodb.active_userbase()
            broadcast_msg = message.reply_to_message
            buttons_text = message.text.split(None, 1)[1] if len(message.text.split(None, 1)) > 1 else ""
            reply_markup = parse_broadcast_buttons(buttons_text)
            total = 0
            successful = 0
            blocked = 0
            deleted = 0
            unsuccessful = 0
            not_started = 0
    
            pls_wait = await message.reply("<blockquote><i>Broadcasting Message.. This will Take Some Time</i></blockquote>")
            
            failed_ids = []
            for chat_id in query:
                try:
                    # Send the message and capture the result
                    sent_msg = await broadcast_msg.copy(chat_id, reply_markup=reply_markup)
                    successful += 1
    
                    # Pin the sent message immediately after broadcasting
                    await client.pin_chat_message(chat_id=chat_id, message_id=sent_msg.id, both_sides=True)
                except FloodWait as e:
                    # Telegram ne bola itna wait karo, uske baad retry karo (max 1 retry)
                    await asyncio.sleep(e.x)
                    try:
                        sent_msg = await broadcast_msg.copy(chat_id, reply_markup=reply_markup)
                        successful += 1
                        await client.pin_chat_message(chat_id=chat_id, message_id=sent_msg.id, both_sides=True)
                    except Exception as e2:
                        print(f"Failed to send/pin message to {chat_id} after FloodWait retry: {e2}")
                        unsuccessful += 1
                        failed_ids.append(chat_id)
                except UserIsBlocked:
                    await client.mongodb.mark_inactive(chat_id)
                    blocked += 1
                except InputUserDeactivated:
                    await client.mongodb.mark_inactive(chat_id)
                    deleted += 1
                except (Forbidden, PeerIdInvalid, ChatAdminRequired) as e:
                    # FIX: pehle yahan user ko DB se turant delete kar diya jaata tha,
                    # lekin ye errors hamesha permanent "user gone" nahi hote (temporary
                    # Telegram-side issue bhi ho sakta hai). Ab delete NAHI karte —
                    # sirf unsuccessful count karke retry list me daal dete hain, taaki
                    # genuine active users galti se userbase se na hat jayen.
                    print(f"Forbidden/PeerIdInvalid/ChatAdminRequired for {chat_id}: {e}")
                    if isinstance(e, PeerIdInvalid):
                        # FALLBACK: Pyrogram peer cache khaali hai -> Bot API se bhejo
                        _res = await _botapi_copy(client, chat_id, broadcast_msg.chat.id, broadcast_msg.id, reply_markup, pin=True)
                        if _res == "ok":
                            successful += 1
                        elif _res == "blocked":
                            await client.mongodb.mark_inactive(chat_id)
                            blocked += 1
                        elif _res == "deactivated":
                            await client.mongodb.mark_inactive(chat_id)
                            deleted += 1
                        elif _res == "not_started":
                            await client.mongodb.mark_inactive(chat_id, "not_started")
                            not_started += 1
                        else:
                            unsuccessful += 1
                            failed_ids.append(chat_id)
                    else:
                        unsuccessful += 1
                        failed_ids.append(chat_id)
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
                failed_ids, message.reply_to_message.chat.id, message.reply_to_message.id, buttons_text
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
    <b>Never Started Bot :</b> <code>{not_started}</code>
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
    buttons_text = failed_data.get("buttons_text", "")
    reply_markup = parse_broadcast_buttons(buttons_text)

    try:
        broadcast_msg = await client.get_messages(source_chat_id, source_msg_id)
    except Exception as e:
        return await message.reply(f"<blockquote><i>Couldn't fetch the original broadcast message: {e}</i></blockquote>")

    total = 0
    successful = 0
    blocked = 0
    deleted = 0
    unsuccessful = 0
    not_started = 0
    still_failed_ids = []

    pls_wait = await message.reply(f"<blockquote><i>Retrying broadcast to {len(user_ids)} failed users..</i></blockquote>")

    for chat_id in user_ids:
        try:
            await broadcast_msg.copy(chat_id, reply_markup=reply_markup)
            successful += 1
        except FloodWait as e:
            await asyncio.sleep(e.x)
            try:
                await broadcast_msg.copy(chat_id, reply_markup=reply_markup)
                successful += 1
            except Exception as e2:
                print(f"Retry failed for {chat_id} after FloodWait: {e2}")
                unsuccessful += 1
                still_failed_ids.append(chat_id)
        except UserIsBlocked:
            await client.mongodb.mark_inactive(chat_id)
            blocked += 1
        except InputUserDeactivated:
            await client.mongodb.mark_inactive(chat_id)
            deleted += 1
        except (Forbidden, PeerIdInvalid, ChatAdminRequired) as e:
            print(f"Forbidden/PeerIdInvalid/ChatAdminRequired for {chat_id}: {e}")
            if isinstance(e, PeerIdInvalid):
                # FALLBACK: Pyrogram peer cache khaali hai -> Bot API se bhejo
                _res = await _botapi_copy(client, chat_id, broadcast_msg.chat.id, broadcast_msg.id, reply_markup, pin=False)
                if _res == "ok":
                    successful += 1
                elif _res == "blocked":
                    await client.mongodb.mark_inactive(chat_id)
                    blocked += 1
                elif _res == "deactivated":
                    await client.mongodb.mark_inactive(chat_id)
                    deleted += 1
                elif _res == "not_started":
                    await client.mongodb.mark_inactive(chat_id, "not_started")
                    not_started += 1
                else:
                    unsuccessful += 1
                    still_failed_ids.append(chat_id)
            else:
                unsuccessful += 1
                still_failed_ids.append(chat_id)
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
    await client.mongodb.save_failed_broadcast(still_failed_ids, source_chat_id, source_msg_id, buttons_text)

    status = f"""<blockquote><b><u>Retry Broadcast Completed</u></b></blockquote>
<blockquote expandable><b>Retried :</b> <code>{total}</code>
<b>Successful :</b> <code>{successful}</code>
<b>Blocked Users :</b> <code>{blocked}</code>
<b>Deleted Accounts :</b> <code>{deleted}</code>
<b>Never Started Bot :</b> <code>{not_started}</code>
<b>Still Unsuccessful :</b> <code>{unsuccessful}</code></blockquote>"""

    return await pls_wait.edit(status)