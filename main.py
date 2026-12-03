import os
import random
import asyncio
import qrcode
from io import BytesIO
from pyrogram import Client, filters
from pyrogram.types import InlineKeyboardMarkup, InlineKeyboardButton
import psycopg2
from flask import Flask
from threading import Thread

# ================= CONFIG =================
API_ID = 36521853
API_HASH = "81d0dd3e94f2cc91c801aa0e33534cc0"
BOT_TOKEN = "9098871491:AAF0mdD_ZFl7XcrMTvLNA-x_vBCkXol5bYE"
ADMIN_ID = 8842182370
ADMIN_UPI = "Aadityasharma@nyes"
PAYEE_NAME = "Aaditya"
DATABASE_URL = "postgresql://dice_db_bfwd_user:6076A2JDlSemomGwUgZHmlS5T7eUTLw2@dpg-dc79j440916s73f1385g-a.ohio-postgres.render.com/dice_db_bfwd"
# =================================================

# ================= WEB SERVER =================
web_app = Flask(__name__)
@web_app.route('/')
def home(): return "Bot is Running!"
def run_web():
    port = int(os.environ.get("PORT", 8080))
    web_app.run(host='0.0.0.0', port=port)

# ================= DATABASE =================
def get_db():
    try:
        if not DATABASE_URL: return None
        return psycopg2.connect(DATABASE_URL, sslmode='require')
    except Exception as e:
        print(f"DB Error: {e}")
        return None

def init_db():
    conn = get_db()
    if conn:
        try:
            cur = conn.cursor()
            cur.execute('''CREATE TABLE IF NOT EXISTS users (user_id BIGINT PRIMARY KEY, balance REAL DEFAULT 0, upi TEXT DEFAULT '', tip_allowed BOOLEAN DEFAULT TRUE)''')
            cur.execute('''CREATE TABLE IF NOT EXISTS withdraws (id SERIAL PRIMARY KEY, user_id BIGINT, amount REAL, status TEXT DEFAULT 'Pending')''')
            conn.commit()
            cur.close()
            print("Database initialized successfully.")
        except Exception as e:
            print(f"Init DB Error: {e}")
        finally:
            conn.close()

def get_bal(uid):
    if uid == ADMIN_ID: return 9999999.0
    conn = get_db()
    if not conn: return 0.0
    try:
        cur = conn.cursor()
        cur.execute("SELECT balance FROM users WHERE user_id=%s", (uid,))
        res = cur.fetchone()
        cur.close()
        return res[0] if res else 0.0
    except Exception:
        return 0.0
    finally:
        conn.close()

def update_bal(uid, amt):
    if uid == ADMIN_ID: return
    conn = get_db()
    if not conn: return
    try:
        cur = conn.cursor()
        cur.execute("INSERT INTO users (user_id) VALUES (%s) ON CONFLICT (user_id) DO NOTHING", (uid,))
        cur.execute("UPDATE users SET balance = balance + %s WHERE user_id=%s", (amt, uid))
        conn.commit()
        cur.close()
    except Exception as e:
        print(f"Update Bal Error: {e}")
    finally:
        conn.close()

def set_upi(uid, upi):
    conn = get_db()
    if not conn: return
    try:
        cur = conn.cursor()
        cur.execute("INSERT INTO users (user_id) VALUES (%s) ON CONFLICT (user_id) DO NOTHING", (uid,))
        cur.execute("UPDATE users SET upi=%s WHERE user_id=%s", (upi, uid))
        conn.commit()
        cur.close()
    except Exception as e:
        print(f"Set UPI Error: {e}")
    finally:
        conn.close()

def check_tip_allowed(uid):
    conn = get_db()
    if not conn: return True
    try:
        cur = conn.cursor()
        cur.execute("SELECT tip_allowed FROM users WHERE user_id=%s", (uid,))
        res = cur.fetchone()
        cur.close()
        return res[0] if res else True
    except: return True
    finally: conn.close()

def set_tip_allowed(uid, status):
    conn = get_db()
    if not conn: return
    try:
        cur = conn.cursor()
        cur.execute("INSERT INTO users (user_id) VALUES (%s) ON CONFLICT (user_id) DO NOTHING", (uid,))
        cur.execute("UPDATE users SET tip_allowed = %s WHERE user_id=%s", (status, uid))
        conn.commit()
        cur.close()
    except Exception as e:
        print(f"Set Tip Error: {e}")
    finally:
        conn.close()

def reset_all_balances():
    conn = get_db()
    if not conn: return False
    try:
        cur = conn.cursor()
        cur.execute("UPDATE users SET balance = 0") # Sabka balance 0
        conn.commit()
        cur.close()
        return True
    except Exception as e:
        print(f"Reset Bal Error: {e}")
        return False
    finally:
        conn.close()

init_db()

# ================= BOT LOGIC =================
app = Client("my_bot", api_id=API_ID, api_hash=API_HASH, bot_token=BOT_TOKEN, in_memory=True)
user_states = {}
active_flights = {}
active_chickens = {}

# ---------- BUTTONS ----------
def main_menu_buttons():
    return [
        [InlineKeyboardButton("🎮 Play Games", callback_data="play_menu")],
        [InlineKeyboardButton("💰 Check Balance", callback_data="check_balance")],
        [InlineKeyboardButton("💳 Deposit", callback_data="deposit"), InlineKeyboardButton("💸 Withdraw", callback_data="withdraw")],
        [InlineKeyboardButton("📜 Withdraw History", callback_data="history")],
        [InlineKeyboardButton("🆘 Support (SOS)", callback_data="support")]
    ]

def game_menu_buttons():
    return [
        [InlineKeyboardButton("🎲 Dice Game", callback_data="game_dice"), InlineKeyboardButton("✈️ Air Plane", callback_data="game_plane")],
        [InlineKeyboardButton("🐔 Chicken Road", callback_data="game_chicken")],
        [InlineKeyboardButton("🔙 Back", callback_data="back")]
    ]

def admin_menu_buttons():
    return [
        [InlineKeyboardButton("➕ Add Balance", callback_data="admin_add_bal"), InlineKeyboardButton("📢 Broadcast", callback_data="admin_broadcast")],
        [InlineKeyboardButton("👥 All Users", callback_data="admin_users"), InlineKeyboardButton("⏳ Pending Withdraws", callback_data="admin_pending")]
    ]

# ---------- START COMMAND ----------
@app.on_message(filters.command("start"))
async def start_cmd(client, message):
    uid = message.from_user.id
    user_states.pop(uid, None)
    try:
        update_bal(uid, 0)
        bal = get_bal(uid)
        await message.reply_text(
            f"🎲 **Betting Game**\n\n💰 Balance: ₹{bal}\n\nOption chunein:",
            reply_markup=InlineKeyboardMarkup(main_menu_buttons())
        )
    except Exception as e:
        print(f"Start Error: {e}")
        await message.reply_text("⚠️ **Database Error!** Thodi der baad try karein.", reply_markup=InlineKeyboardMarkup(main_menu_buttons()))

# ---------- BALANCE COMMAND ----------
@app.on_message(filters.command(["balance", "bal"]))
async def balance_cmd(client, message):
    uid = message.from_user.id
    bal = get_bal(uid)
    await message.reply_text(f"💰 **Aapka Current Balance: ₹{bal}**")

# ---------- RESET ALL COMMAND (ADMIN ONLY) ----------
@app.on_message(filters.command("resetall") & filters.user(ADMIN_ID))
async def resetall_cmd(client, message):
    if reset_all_balances():
        await message.reply_text("✅ **Sabhi users ka balance 0 kar diya gaya hai!**\n(Admin ka balance safe hai)")
    else:
        await message.reply_text("❌ **Error!** Database connect nahi ho raha.")

# ---------- TIP COMMANDS ----------
@app.on_message(filters.command("tip"))
async def tip_cmd(client, message):
    args = message.text.split()
    if message.reply_to_message:
        target_user = message.reply_to_message.from_user
        if target_user.id == message.from_user.id:
            await message.reply_text("❌ Aap khud ko tip nahi de sakte!"); return
        if target_user.is_bot:
            await message.reply_text("❌ Bot ko tip nahi de sakte!"); return
        try:
            amt = float(args[1]); target_id = target_user.id; target_name = target_user.first_name
        except:
            await message.reply_text("❌ Galat format! Sahi tarika: Kisi ke message ko reply karke `/tip 10` likhein."); return
    elif len(args) == 3:
        try:
            target_id = int(args[1]); amt = float(args[2]); target_name = f"User {target_id}"
        except:
            await message.reply_text("❌ Galat format! Sahi tarika: `/tip <User_ID> <Amount>`"); return
    else:
        await message.reply_text("❌ **Tip kaise dein?**\n\n1️⃣ Reply karke: `/tip 10`\n2️⃣ User ID se: `/tip 12345678 50`"); return

    if not check_tip_allowed(message.from_user.id):
        await message.reply_text("❌ Admin ne aapko tip dene se block kar diya hai! (Untip laga hua hai)"); return

    if amt <= 0: await message.reply_text("❌ Amount 0 se zyada hona chahiye."); return
    sender_bal = get_bal(message.from_user.id)
    if sender_bal < amt: await message.reply_text(f"❌ Aapke paas balance kam hai. Aapka balance: ₹{sender_bal}"); return
    if target_id == message.from_user.id: await message.reply_text("❌ Aap khud ko tip nahi de sakte!"); return

    update_bal(message.from_user.id, -amt)
    update_bal(target_id, amt)
    await message.reply_text(f"🎁 **Tip Successful!**\n\n👤 **{message.from_user.first_name}** ne **{target_name}** ko ₹{amt} ka tip diya!")
    try: await client.send_message(target_id, f"🎁 **Tip Received!**\n\n{message.from_user.first_name} ne aapko ₹{amt} ka tip diya hai!")
    except: pass

# ---------- BLOCK TIP & UNBLOCK TIP (REPLY & ID DONO) ----------
@app.on_message(filters.command(["blocktip", "btip"]) & filters.user(ADMIN_ID))
async def blocktip_cmd(client, message):
    args = message.text.split()
    if message.reply_to_message:
        target_id = message.reply_to_message.from_user.id
        set_tip_allowed(target_id, False)
        await message.reply_text(f"🚫 **User `{target_id}` ko tip dene se block kar diya gaya hai!**")
    elif len(args) == 2:
        try:
            target_id = int(args[1])
            set_tip_allowed(target_id, False)
            await message.reply_text(f"🚫 **User `{target_id}` ko tip dene se block kar diya gaya hai!**")
        except: await message.reply_text("❌ Galat User ID.")
    else: await message.reply_text("❌ Format: `/blocktip <User_ID>` ya kisi ke message par reply karke `/blocktip` likhein.")

@app.on_message(filters.command("tip1") & filters.user(ADMIN_ID))
async def tip1_cmd(client, message):
    args = message.text.split()
    if message.reply_to_message:
        target_id = message.reply_to_message.from_user.id
        set_tip_allowed(target_id, True)
        await message.reply_text(f"✅ **User `{target_id}` ko tip dene ki permission wapas de di gayi hai!**")
    elif len(args) == 2:
        try:
            target_id = int(args[1])
            set_tip_allowed(target_id, True)
            await message.reply_text(f"✅ **User `{target_id}` ko tip dene ki permission wapas de di gayi hai!**")
        except: await message.reply_text("❌ Galat User ID.")
    else: await message.reply_text("❌ Format: `/tip1 <User_ID>` ya kisi ke message par reply karke `/tip1` likhein.")

# ---------- ADMIN COMMAND ----------
@app.on_message(filters.command("admin") & filters.user(ADMIN_ID))
async def admin_command(client, message):
    await message.reply_text("👑 **Admin Panel**\n\nKya karna hai?", reply_markup=InlineKeyboardMarkup(admin_menu_buttons()))

# ---------- CALLBACKS ----------
@app.on_callback_query()
async def callbacks(client, query):
    uid = query.from_user.id
    data = query.data

    if data.startswith("admin_") and uid != ADMIN_ID:
        await query.answer("❌ Yeh sirf Admin ke liye hai!", show_alert=True); return

    if data == "check_balance":
        bal = get_bal(uid)
        await query.answer(f"💰 Aapka Balance: ₹{bal}", show_alert=True)

    elif data == "support":
        user_states[uid] = {"action": "support_ticket"}
        await query.message.edit_text("🆘 **Support**\n\nKripya apni problem type karein. Aapka message direct Admin ko jayega.")

    elif data == "admin_add_bal":
        user_states[uid] = {"action": "admin_add_bal_uid"}
        await query.message.edit_text("📝 Kis user ko balance dena hai? **User ID** type karein:")

    elif data == "admin_broadcast":
        user_states[uid] = {"action": "admin_broadcast_msg"}
        await query.message.edit_text("📢 Broadcast message type karein:")

    elif data == "admin_users":
        conn = get_db()
        if not conn: return
        cur = conn.cursor(); cur.execute("SELECT user_id, balance FROM users"); users = cur.fetchall(); conn.close()
        text = f"👥 **Total Users: {len(users)}**\n\n"
        for u in users[:20]: text += f"ID: `{u[0]}` | Bal: ₹{u[1]}\n"
        await query.message.edit_text(text, reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Back", callback_data="admin_back")]]))

    elif data == "admin_pending":
        conn = get_db()
        if not conn: return
        cur = conn.cursor(); cur.execute("SELECT user_id, amount FROM withdraws WHERE status='Pending'"); withdraws = cur.fetchall(); conn.close()
        if not withdraws:
            await query.message.edit_text("✅ Koi pending withdraw nahi.", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Back", callback_data="admin_back")]])); return
        text = "⏳ **Pending Withdraws:**\n\n"; buttons = []
        for w in withdraws:
            text += f"User: `{w[0]}` | Amt: ₹{w[1]}\n"
            buttons.append([InlineKeyboardButton(f"✅ Approve {w[1]} ({w[0]})", callback_data=f"w_app_{w[0]}_{w[1]}")])
        buttons.append([InlineKeyboardButton("🔙 Back", callback_data="admin_back")])
        await query.message.edit_text(text, reply_markup=InlineKeyboardMarkup(buttons))

    elif data == "admin_back":
        user_states.pop(uid, None)
        await query.message.edit_text("👑 **Admin Panel**\n\nKya karna hai?", reply_markup=InlineKeyboardMarkup(admin_menu_buttons()))

    elif data == "play_menu":
        user_states.pop(uid, None)
        bal = get_bal(uid)
        await query.message.edit_text(f"🎮 **Game Menu**\n\n💰 Balance: ₹{bal}\n\nKaunsa game khelna hai?", reply_markup=InlineKeyboardMarkup(game_menu_buttons()))

    elif data.startswith("game_"):
        game_type = data.split("_")[1]
        bal = get_bal(uid)
        user_states[uid] = {"action": "bet_amount_input", "game": game_type}
        game_name = {"dice": "🎲 Dice Game", "plane": "✈️ Air Plane", "chicken": "🐔 Chicken Road"}.get(game_type, "Game")
        await query.message.edit_text(f"{game_name}\n\n💰 Balance: ₹{bal}\n\n**Apna bet amount type karein** (koi bhi amount):")

    # ---------- AIRPLANE GAME ----------
    elif data.startswith("plane_start_"):
        amt = float(data.split("_")[2])
        if get_bal(uid) < amt: await query.answer("❌ Balance kam hai!", show_alert=True); return
        update_bal(uid, -amt)
        
        if random.random() < 0.70: multiplier = round(random.uniform(1.10, 1.70), 2)
        else: multiplier = round(random.uniform(1.71, 1.80), 2)

        active_flights[uid] = {"multiplier": multiplier, "status": "flying", "amt": amt}
        await query.message.edit_text(f"✈️ **Plane Ud Raha Hai...**\n\n💰 **Bet:** ₹{amt}\n📈 **Current Multiplier:** 1.0x\n\nJaldi se CASHOUT dabayein!", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("💰 CASHOUT (1.0x)", callback_data="plane_cashout")]]))
        
        curr_multi = 1.0
        while curr_multi < multiplier:
            await asyncio.sleep(0.5) 
            if uid not in active_flights or active_flights[uid]["status"] != "flying": return 
            curr_multi += 0.10
            if curr_multi >= multiplier: curr_multi = multiplier; break
            if uid in active_flights:
                try: await query.message.edit_text(f"✈️ **Plane Ud Raha Hai...**\n\n💰 **Bet:** ₹{amt}\n📈 **Current Multiplier:** {curr_multi:.2f}x\n\nJaldi se CASHOUT dabayein!", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton(f"💰 CASHOUT ({curr_multi:.2f}x)", callback_data="plane_cashout")]]))
                except: pass
        
        if uid in active_flights and active_flights[uid]["status"] == "flying":
            active_flights[uid]["status"] = "crashed"
            await query.message.edit_text(f"💥 **Plane Crash Ho Gaya!**\n\n📉 **Crash Multiplier:** {multiplier:.2f}x\n\n❌ Aapne cashout nahi kiya.\n💸 ₹{amt} ka nuksan hua.", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Back to Games", callback_data="play_menu")]]))
            del active_flights[uid]

    elif data == "plane_cashout":
        if uid not in active_flights or active_flights[uid]["status"] != "flying":
            await query.answer("❌ Game khatam!", show_alert=True); return
        active_flights[uid]["status"] = "cashed_out"; amt = active_flights[uid]["amt"]
        try: curr_multi = float(query.message.text.split("Multiplier:** ")[1].split("x")[0])
        except: curr_multi = 1.1
        total_win = amt * curr_multi
        commission = 1 if amt < 10 else 2
        final_win = total_win - commission
        if final_win < 0: final_win = 0
        update_bal(uid, final_win)
        await query.message.edit_text(f"✅ **Cashout Successful!**\n\n📈 **Multiplier:** {curr_multi:.2f}x\n💰 **Bet:** ₹{amt}\n💵 **Total Win:** ₹{final_win:.2f}\n*(Commission: ₹{commission} kata gaya)*", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Back", callback_data="play_menu")]]))
        del active_flights[uid]

    # ---------- CHICKEN ROAD GAME ----------
    elif data.startswith("chicken_start_"):
        amt = float(data.split("_")[2])
        if get_bal(uid) < amt: await query.answer("❌ Balance kam hai!", show_alert=True); return
        update_bal(uid, -amt)
        
        if random.random() < 0.70: multiplier = round(random.uniform(1.10, 1.70), 2)
        else: multiplier = round(random.uniform(1.71, 1.80), 2)

        active_chickens[uid] = {"multiplier": multiplier, "status": "running", "amt": amt}
        await query.message.edit_text(f"🐔 **Chicken Road Par Bhag Raha Hai...**\n\n💰 **Bet:** ₹{amt}\n📈 **Current Multiplier:** 1.0x\n\nJaldi se CASHOUT dabayein warna car aa jayegi!", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("💰 CASHOUT (1.0x)", callback_data="chicken_cashout")]]))
        
        curr_multi = 1.0
        while curr_multi < multiplier:
            await asyncio.sleep(0.5) 
            if uid not in active_chickens or active_chickens[uid]["status"] != "running": return 
            curr_multi += 0.10
            if curr_multi >= multiplier: curr_multi = multiplier; break
            if uid in active_chickens:
                try: await query.message.edit_text(f"🐔 **Chicken Road Par Bhag Raha Hai...**\n\n💰 **Bet:** ₹{amt}\n📈 **Current Multiplier:** {curr_multi:.2f}x\n\nJaldi se CASHOUT dabayein!", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton(f"💰 CASHOUT ({curr_multi:.2f}x)", callback_data="chicken_cashout")]]))
                except: pass
        
        if uid in active_chickens and active_chickens[uid]["status"] == "running":
            active_chickens[uid]["status"] = "crashed"
            await query.message.edit_text(f"🚗 **Car aa gayi!**\n\n📉 **Crash Multiplier:** {multiplier:.2f}x\n\n❌ Aapne cashout nahi kiya.\n💸 ₹{amt} ka nuksan hua.", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Back to Games", callback_data="play_menu")]]))
            del active_chickens[uid]

    elif data == "chicken_cashout":
        if uid not in active_chickens or active_chickens[uid]["status"] != "running":
            await query.answer("❌ Game khatam!", show_alert=True); return
        active_chickens[uid]["status"] = "cashed_out"; amt = active_chickens[uid]["amt"]
        try: curr_multi = float(query.message.text.split("Multiplier:** ")[1].split("x")[0])
        except: curr_multi = 1.1
        total_win = amt * curr_multi
        commission = 1 if amt < 10 else 2
        final_win = total_win - commission
        if final_win < 0: final_win = 0
        update_bal(uid, final_win)
        await query.message.edit_text(f"✅ **Cashout Successful!**\n\n📈 **Multiplier:** {curr_multi:.2f}x\n💰 **Bet:** ₹{amt}\n💵 **Total Win:** ₹{final_win:.2f}\n*(Commission: ₹{commission} kata gaya)*", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Back", callback_data="play_menu")]]))
        del active_chickens[uid]

    # ---------- DICE GAME ----------
    elif data in ["roll_s", "roll_b"]:
        if uid not in user_states or "bet_amt" not in user_states[uid]:
            await query.answer("❌ Pehle amount chunein!", show_alert=True); return
        
        amt = user_states[uid]["bet_amt"]
        
        if random.random() < 0.70:
            if data.split("_")[1] == "s": val = random.choice([4, 5, 6])
            else: val = random.choice([1, 2, 3])
        else:
            if data.split("_")[1] == "s": val = random.choice([1, 2, 3])
            else: val = random.choice([4, 5, 6])

        is_win = (data.split("_")[1] == ("s" if val <= 3 else "b"))

        if is_win:
            commission = 1 if amt < 10 else 2
            total_win = amt * 1.8 
            win_amt = total_win - commission
            update_bal(uid, win_amt)
            msg = f"🏆 **Result: {val}**\n\n🎉 **{query.from_user.first_name} Jeet Gaya!**\n💰 ₹{win_amt:.2f} add hue.\n*(Commission: ₹{commission} kata gaya)*"
        else:
            update_bal(uid, -amt)
            msg = f"❌ **Result: {val}**\n\n😔 **{query.from_user.first_name} Haar Gaya!**\n💸 ₹{amt} kate."

        new_bal = get_bal(uid)
        await query.message.edit_text(f"{msg}\n\n💰 **New Balance: ₹{new_bal}**", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Back to Games", callback_data="play_menu")]]))
        if uid in user_states: del user_states[uid]

    elif data == "back":
        user_states.pop(uid, None)
        bal = get_bal(uid)
        await query.message.edit_text(f"🎲 **Betting Game**\n\n💰 Balance: ₹{bal}\n\nOption chunein:", reply_markup=InlineKeyboardMarkup(main_menu_buttons()))

    elif data == "history":
        conn = get_db()
        if not conn: return
        cur = conn.cursor(); cur.execute("SELECT amount, status FROM withdraws WHERE user_id=%s ORDER BY id DESC LIMIT 5", (uid,)); history = cur.fetchall(); conn.close()
        if not history:
            await query.message.edit_text("📜 Koi history nahi.", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Back", callback_data="back")]])); return
        text = "📜 **Withdraw History:**\n\n"
        for h in history: text += f"₹{h[0]} - **{h[1]}**\n"
        await query.message.edit_text(text, reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Back", callback_data="back")]]))

    elif data == "deposit":
        user_states[uid] = {"action": "deposit_amount"}
        await query.message.edit_text("💰 **Deposit**\n\nKitne rupaye add karne hain? (Sirf number type karein):")

    elif data == "withdraw":
        bal = get_bal(uid)
        if bal <= 0: await query.answer("❌ Balance 0 hai!", show_alert=True); return
        user_states[uid] = {"action": "withdraw_amount"}
        await query.message.edit_text(f"💸 **Withdraw**\n\n💰 Balance: ₹{bal}\n\nKitne rupaye withdraw karne hain? (Sirf number):")

    elif data.startswith("w_app_"):
        if uid != ADMIN_ID: return
        _, t_uid, amt = data.split("_"); t_uid = int(t_uid); amt = float(amt)
        update_bal(t_uid, amt)
        conn = get_db(); cur = conn.cursor(); cur.execute("UPDATE withdraws SET status='Success' WHERE user_id=%s AND amount=%s AND status='Pending'", (t_uid, amt)); conn.commit(); conn.close()
        await query.message.edit_text(f"✅ Approved ₹{amt} for `{t_uid}`.")
        try: await client.send_message(t_uid, f"✅ Aapki ₹{amt} withdraw approve ho gayi!")
        except: pass

    elif data.startswith("approve_") or data.startswith("reject_"):
        if uid != ADMIN_ID: return
        action, t_uid, amt = data.split("_"); t_uid = int(t_uid); amt = float(amt)
        if action == "approve":
            update_bal(t_uid, amt)
            conn = get_db(); cur = conn.cursor(); cur.execute("UPDATE withdraws SET status='Success' WHERE user_id=%s AND amount=%s AND status='Pending'", (t_uid, abs(amt))); conn.commit(); conn.close()
            await query.message.edit_text(f"✅ Approved! `{t_uid}` ka balance ₹{amt} badha.")
            try: await client.send_message(t_uid, f"✅ Request approve! ₹{amt} add hue.")
            except: pass
        else:
            conn = get_db(); cur = conn.cursor(); cur.execute("UPDATE withdraws SET status='Rejected' WHERE user_id=%s AND amount=%s AND status='Pending'", (t_uid, abs(amt))); conn.commit(); conn.close()
            await query.message.edit_text(f"❌ Rejected!")
            try: await client.send_message(t_uid, f"❌ Request reject ho gayi.")
            except: pass

# ---------- TEXT HANDLER ----------
@app.on_message(filters.text & ~filters.command(["start", "admin", "tip", "blocktip", "btip", "tip1", "balance", "bal", "resetall"]))
async def handle_text(client, message):
    uid = message.from_user.id
    text = message.text.strip()
    if uid not in user_states: return
    state = user_states[uid].get("action")

    if state == "bet_amount_input":
        try:
            amt = float(text)
            if amt <= 0: await message.reply_text("❌ Amount 0 se zyada."); return
            if amt > get_bal(uid): await message.reply_text(f"❌ Balance kam hai. Aapke paas ₹{get_bal(uid)} hai."); return
            
            game_type = user_states[uid].get("game", "dice")
            user_states[uid]["bet_amt"] = amt
            
            if game_type == "dice":
                buttons = [[InlineKeyboardButton("🔴 Small (1-3)", callback_data="roll_s"), InlineKeyboardButton("🟢 Big (4-6)", callback_data="roll_b")], [InlineKeyboardButton("🔙 Back", callback_data="play_menu")]]
                text_msg = f"🎲 **Dice Bet: ₹{amt}**\n\nSmall ya Big chunein:"
            elif game_type == "plane":
                buttons = [[InlineKeyboardButton("✈️ Start Flight", callback_data=f"plane_start_{amt}")], [InlineKeyboardButton("🔙 Back", callback_data="play_menu")]]
                text_msg = f"✈️ **Air Plane Bet: ₹{amt}**\n\nFlight start karne ke liye neeche click karein. Jaldi cashout karna!"
            elif game_type == "chicken":
                buttons = [[InlineKeyboardButton("🐔 Start Running", callback_data=f"chicken_start_{amt}")], [InlineKeyboardButton("🔙 Back", callback_data="play_menu")]]
                text_msg = f"🐔 **Chicken Road Bet: ₹{amt}**\n\nRoad cross karne ke liye click karein aur jaldi cashout karna!"

            await message.reply_text(text_msg, reply_markup=InlineKeyboardMarkup(buttons))
        except: await message.reply_text("❌ Galat number.")

    elif state == "support_ticket":
        user_mention = f"@{message.from_user.username}" if message.from_user.username else message.from_user.first_name
        try:
            await client.send_message(ADMIN_ID, f"🚨 **Support Ticket**\n\n👤 {user_mention}\n🆔 `{uid}`\n\n📝 {text}")
            await message.reply_text("✅ Admin ko bhej diya. Jaldi reply karenge!")
        except Exception as e: await message.reply_text(f"❌ Error: {e}")
        del user_states[uid]

    elif state == "admin_add_bal_uid":
        try:
            target = int(text)
            user_states[uid] = {"action": "admin_add_bal_amt", "target": target}
            await message.reply_text(f"User `{target}` ko kitne rupaye? (Sirf number)")
        except: await message.reply_text("❌ Galat User ID.")

    elif state == "admin_add_bal_amt":
        try:
            amt = float(text); target = user_states[uid]["target"]
            update_bal(target, amt)
            await message.reply_text(f"✅ `{target}` ko ₹{amt} de diye.")
            try: await client.send_message(target, f"🎁 Admin ne aapko ₹{amt} diye hain.")
            except: pass
            del user_states[uid]
        except: await message.reply_text("❌ Galat amount.")

    elif state == "admin_broadcast_msg":
        conn = get_db()
        if not conn: return
        cur = conn.cursor(); cur.execute("SELECT user_id FROM users"); users = cur.fetchall(); conn.close()
        success = 0
        for u in users:
            try: await client.send_message(u[0], text); success += 1
            except: pass
        await message.reply_text(f"✅ {success} users ko bhej diya.")
        del user_states[uid]

    elif state == "deposit_amount":
        try:
            amt = float(text)
            if amt <= 0: await message.reply_text("❌ Amount 0 se zyada."); return
            user_states[uid] = {"action": "deposit_utr", "amount": amt}
            qr_data = f"upi://pay?pa={ADMIN_UPI}&pn={PAYEE_NAME}&cu=INR&am={amt}"
            qr = qrcode.make(qr_data); bio = BytesIO(); bio.name = 'qr.png'; qr.save(bio, 'PNG'); bio.seek(0)
            await client.send_photo(message.chat.id, photo=bio, caption=f"💰 **Deposit ₹{amt}**\n\nQR scan karein.\nPayment ke baad **12-digit UTR** type karein.")
        except: await message.reply_text("❌ Galat number.")

    elif state == "deposit_utr":
        amt = user_states[uid]["amount"]
        if text.isdigit() and len(text) >= 10:
            admin_buttons = InlineKeyboardMarkup([[InlineKeyboardButton("✅ Approve", callback_data=f"approve_{uid}_{amt}"), InlineKeyboardButton("❌ Reject", callback_data=f"reject_{uid}_{amt}")]])
            await client.send_message(ADMIN_ID, f"🚨 **DEPOSIT**\nUser: `{uid}`\nAmt: ₹{amt}\nUTR: `{text}`", reply_markup=admin_buttons)
            await message.reply_text("⏳ Request bhej di. Wait karein.")
            del user_states[uid]
        else: await message.reply_text("❌ Galat UTR.")

    elif state == "withdraw_amount":
        try:
            amt = float(text); bal = get_bal(uid)
            if amt <= 0: await message.reply_text("❌ Amount 0 se zyada."); return
            if amt > bal: await message.reply_text(f"❌ Balance kam hai. Aapke paas ₹{bal} hai."); return
            user_states[uid] = {"action": "withdraw_upi", "amount": amt}
            await message.reply_text(f"💸 **Withdraw ₹{amt}**\n\nUPI ID type karein (jaise: name@paytm)")
        except: await message.reply_text("❌ Galat number.")

    elif state == "withdraw_upi":
        amt = user_states[uid]["amount"]
        if "@" in text and " " not in text:
            set_upi(uid, text)
            conn = get_db()
            if not conn: return
            cur = conn.cursor(); cur.execute("INSERT INTO withdraws (user_id, amount, status) VALUES (%s, %s, 'Pending')", (uid, amt)); conn.commit(); conn.close()
            admin_buttons = InlineKeyboardMarkup([[InlineKeyboardButton("✅ Approve", callback_data=f"w_app_{uid}_{amt}"), InlineKeyboardButton("❌ Reject", callback_data=f"reject_{uid}_{amt}")]])
            await client.send_message(ADMIN_ID, f"🚨 **WITHDRAW**\nUser: `{uid}`\nAmt: ₹{amt}\nUPI: `{text}`", reply_markup=admin_buttons)
            await message.reply_text(f"✅ Request bhej di. Approve hone par ₹{amt} aayega.")
            del user_states[uid]
        else: await message.reply_text("❌ Galat UPI ID.")

# ================= START =================
if __name__ == "__main__":
    Thread(target=run_web, daemon=True).start()
    print("Bot Start Ho Raha Hai...")
    app.run()
