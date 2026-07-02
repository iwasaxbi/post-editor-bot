"""
DIAGNOSTIC / TRACE PLUGIN — TEMPORARY
======================================
Isko plugins/ folder mein daal do (naam: zzz_debug_trace.py).
Ye file kisi existing feature ko touch nahi karti — sirf logging ke liye hai.
Kaam ho jaane ke baad ise delete kar dena.

KYA KARTA HAI:
- Sabse pehle (group=-9999) — RAW message aata hi print karega, chahe
  koi aur handler use rok de. Agar YE bhi print nahi hota, matlab
  Pyrogram tak message pahunch hi nahi raha (network/webhook/dispatcher
  level issue) — bahut rare.
- Beech mein (group=-150) — post_manager.py ke handler (-100) se PEHLE
  print karega, taaki pata chale ki uss tak pahunchne se pehle sab
  normal hai.
- Sabse aakhir mein (group=9999) — agar ye print hota hai, matlab
  message poore pipeline se safely nikal gaya, aur agar kisi bhi
  handler ne action nahi liya to ye sirf routing/logic ka issue hai,
  interception ka nahi.
- Pyromod ke ACTIVE LISTENERS bhi check karega (agar koi listener
  stuck hai kisi user ke liye, ye wo bhi dikha dega).

LOGS MEIN DHOONDO:
  [TRACE-1] ... => agar ye missing hai, message Pyrogram tak nahi pahuncha
  [TRACE-2] ... => agar ye missing hai lekin TRACE-1 print hua,
                    matlab beech mein koi handler stop_propagation()
                    kar raha hai ya crash ho raha hai (silently)
  [TRACE-3] ... => agar ye missing hai, matlab post_manager se pehle
                    hi koi cheez rok rahi hai
  [TRACE-END] ... => agar ye print hota hai, message pura pipeline
                    paar kar gaya — matlab post_manager ka apna
                    internal logic issue hai, interception nahi
"""

from pyrogram import Client, filters
from pyrogram.types import Message

# ============================================================
# STAGE 1 — SABSE PEHLE, KISI SE BHI PEHLE (group=-9999)
# ============================================================
@Client.on_message(filters.private, group=-9999)
async def trace_stage_1(client: Client, message: Message):
    uid = message.from_user.id if message.from_user else "unknown"
    print(
        f"[TRACE-1] RAW MESSAGE RECEIVED | user_id={uid} | "
        f"forwarded={bool(message.forward_from_chat or message.forward_sender_name)} | "
        f"forward_from_chat={message.forward_from_chat} | "
        f"text={message.text[:30] if message.text else None} | "
        f"is_admin={uid in getattr(client, 'admins', [])}"
    )

    # Pyromod active listeners check (agar koi stuck listener hai to dikh jayega)
    try:
        listening = getattr(client, "listening", None) or getattr(client, "_listening", None)
        if listening:
            print(f"[TRACE-1] ACTIVE PYROMOD LISTENERS: {listening}")
        else:
            print(f"[TRACE-1] No active pyromod listeners dict found (attr may differ by version)")
    except Exception as e:
        print(f"[TRACE-1] Error checking listeners: {e}")

    # IMPORTANT: yahan return ya stop_propagation NAHI karna — taaki
    # message aage normal handlers tak jaaye jaise already jaata hai.

# ============================================================
# STAGE 2 — post_manager.py (-100) SE THODA PEHLE (group=-150)
# ============================================================
@Client.on_message(filters.private, group=-150)
async def trace_stage_2(client: Client, message: Message):
    uid = message.from_user.id if message.from_user else "unknown"
    print(f"[TRACE-2] Reached group=-150 (just before post_manager's -100) | user_id={uid}")

# ============================================================
# STAGE 3 — post_manager.py (-100) KE TURANT BAAD (group=-99)
# ============================================================
@Client.on_message(filters.private, group=-99)
async def trace_stage_3(client: Client, message: Message):
    uid = message.from_user.id if message.from_user else "unknown"
    print(f"[TRACE-3] Reached group=-99 (just after post_manager's -100) | user_id={uid}")

# ============================================================
# STAGE 4 — SABSE AAKHIR MEIN, SAARE HANDLERS KE BAAD (group=9999)
# ============================================================
@Client.on_message(filters.private, group=9999)
async def trace_stage_end(client: Client, message: Message):
    uid = message.from_user.id if message.from_user else "unknown"
    print(f"[TRACE-END] Message survived ENTIRE pipeline untouched | user_id={uid}")