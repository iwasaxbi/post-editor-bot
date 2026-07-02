"""
DIAGNOSTIC / TRACE PLUGIN — v2 (FIXED: uses LOGGER instead of print)
======================================================================
Pehli file mein humne print() use kiya tha — lekin is container mein
print() ka output BUFFERED hota hai aur turant logs mein nahi dikhta
(ye khud ek clue hai — post_manager.py ke pehle wale debug print()
statements bhi isiliye kabhi nahi dikhe the, chahe handler chal bhi
raha ho).

Ye version client.LOGGER use karta hai (jaisa /start ka log tha),
jo turant flush hota hai aur GUARANTEED dikhega agar handler chala.

INSTRUCTIONS:
1. Purani zzz_debug_trace.py ko DELETE kar do plugins/ se
2. Ye naya file usi naam se (zzz_debug_trace.py) plugins/ mein daalo
3. Bot restart karo
4. Forward test karo, fresh logs dekho
"""

from pyrogram import Client, filters
from pyrogram.types import Message

# ============================================================
# STAGE 1 — SABSE PEHLE (group=-9999)
# ============================================================
@Client.on_message(filters.private, group=-9999)
async def trace_stage_1(client: Client, message: Message):
    uid = message.from_user.id if message.from_user else "unknown"
    is_fwd = bool(message.forward_from_chat or message.forward_sender_name or message.forward_date)
    client.LOGGER(__name__, client.name).info(
        f"[TRACE-1] RAW MSG | user={uid} | forwarded={is_fwd} | "
        f"fwd_chat={message.forward_from_chat} | "
        f"text={(message.text or message.caption or '')[:30]!r} | "
        f"is_admin={uid in getattr(client, 'admins', [])}"
    )

# ============================================================
# STAGE 2 — post_manager.py (-100) SE THODA PEHLE (group=-150)
# ============================================================
@Client.on_message(filters.private, group=-150)
async def trace_stage_2(client: Client, message: Message):
    uid = message.from_user.id if message.from_user else "unknown"
    client.LOGGER(__name__, client.name).info(f"[TRACE-2] Reached group=-150 | user={uid}")

# ============================================================
# STAGE 3 — post_manager.py (-100) KE TURANT BAAD (group=-99)
# ============================================================
@Client.on_message(filters.private, group=-99)
async def trace_stage_3(client: Client, message: Message):
    uid = message.from_user.id if message.from_user else "unknown"
    client.LOGGER(__name__, client.name).info(f"[TRACE-3] Reached group=-99 (post -100 already ran) | user={uid}")

# ============================================================
# STAGE 4 — SABSE AAKHIR MEIN (group=9999)
# ============================================================
@Client.on_message(filters.private, group=9999)
async def trace_stage_end(client: Client, message: Message):
    uid = message.from_user.id if message.from_user else "unknown"
    client.LOGGER(__name__, client.name).info(f"[TRACE-END] Survived ENTIRE pipeline | user={uid}")