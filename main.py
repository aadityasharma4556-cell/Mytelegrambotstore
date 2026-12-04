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
        except Exception as e: print(e)
        finally: conn.close()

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
    except Exception: return 0.0
    finally: conn.close()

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
    except Exception as e: print(f"Update Bal Error: {e}")
    finally: conn.close()

def set_upi(uid, upi):
    conn = get_db()
    if not conn: return
    try:
        cur = conn.cursor()
        cur.execute("INSERT INTO users (user_id) VALUES (%s) ON CONFLICT (user_id) DO NOTHING", (uid,))
        cur.execute("UPDATE users SET upi=%s WHERE user_id=%s", (upi, uid))
        conn.commit()
        cur.close()
    except Exception as e: print(f"Set UPI Error: {e}")
    finally: conn.close()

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
    except Exception as e: print(f"Set Tip Error: {e}")
    finally: conn.close()

def reset_all_balances():
    conn = get_db()
    if not conn: return False
    try:
        cur = conn.cursor(); cur.execute("UPDATE users SET balance = 0"); conn.commit(); cur.close(); return True
    except Exception: return False
    finally: conn.close()

def reset_single_balance(uid):
    if uid == ADMIN_ID: return False
    conn = get_db()
    if not conn: return False
    try:
        cur = conn.cursor(); cur.execute("UPDATE users SET balance = 0 WHERE user_id = %s", (uid,)); conn.commit(); cur.close(); return True
    except Exception: return False
    finally: conn.close()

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
        [InlineKeyboardButton("🎲 Dice Game", callback_data="game_dice"), InlineKeyboardButton("🎯 Dart Game", callback_data="game_dart")],
        [InlineKeyboardButton("✈️ Air Plane", callback_data="game_plane"), InlineKeyboardButton("🐔 Chicken Road", callback_data="game_chicken")],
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
        await message.reply_text("⚠️ **Database Error!**", reply_markup=InlineKeyboardMarkup(main_menu_buttons()))

# ---------- BALANCE, RESET, TIP ----------
@app.on_message(filters.command(["balance", "bal"]))
async def balance_cmd(client, message):
    await message.reply_text(f"💰 **Aapka Balance: ₹{get_bal(message.from_user.id)}**")

@app.on_message(filters.command("resetall") & filters.user(ADMIN_ID))
async def resetall_cmd(client, message):
    if reset_all_balances(): await message.reply_text("✅ **Sabka balance 0!**")
    else: await message.reply_text("❌ **Error!**")

@app.on_message(filters.command("reset") & filters.user(ADMIN_ID))
async def reset_single_cmd(client, message):
    args = message.text.split()
    if message.reply_to_message:
        target_id = message.reply_to_message.from_user.id
        if target_id == ADMIN_ID: await message.reply_text("❌ Admin reset nahi hoga!"); return
        if reset_single_balance(target_id): await message.reply_text(f"✅ **User `{target_id}` reset!**")
    elif len(args) == 2:
        try:
            target_id = int(args[1])
            if target_id == ADMIN_ID: await message.reply_text("❌ Admin reset nahi hoga!"); return
            if reset_single_balance(target_id): await message.reply_text(f"✅ **User `{target_id}` reset!**")
        except: await message.reply_text("❌ Galat ID.")
    else: await message.reply_text("❌ Format: `/reset <ID>` ya reply karein.")

@app.on_message(filters.command("tip"))
async def tip_cmd(client, message):
    args = message.text.split()
    if message.reply_to_message:
        target_user = message.reply_to_message.from_user
        if target_user.id == message.from_user.id: await message.reply_text("❌ Khud ko tip nahi!"); return
        try: amt = float(args[1]); target_id = target_user.id; target_name = target_user.first_name
        except: await message.reply_text("❌ Format: `/tip 10`"); return
    elif len(args) == 3:
        try: target_id = int(args[1]); amt = float(args[2]); target_name = f"User {target_id}"
        except: await message.reply_text("❌ Format: `/tip <ID> <Amount>`"); return
    else: await message.reply_text("❌ Format: `/tip 10`"); return

    if not check_tip_allowed(message.from_user.id): await message.reply_text("❌ Aap block hain!"); return
    if amt <= 0: await message.reply_text("❌ Amount 0 se zyada."); return
    if get_bal(message.from_user.id) < amt: await message.reply_text("❌ Balance kam hai."); return
    if target_id == message.from_user.id: await message.reply_text("❌ Khud ko tip nahi!"); return

    update_bal(message.from_user.id, -amt); update_bal(target_id, amt)
    await message.reply_text(f"🎁 **Tip Successful!**\n\n👤 **{message.from_user.first_name}** ne **{target_name}** ko ₹{amt} ka tip diya!")

@app.on_message(filters.command(["blocktip", "btip"]) & filters.user(ADMIN_ID))
async def blocktip_cmd(client, message):
    args = message.text.split()
    if message.reply_to_message:
        target_id = message.reply_to_message.from_user.id
        set_tip_allowed(target_id, False); await message.reply_text(f"🚫 **User `{target_id}` block!**")
    elif len(args) == 2:
        try: target_id = int(args[1]); set_tip_allowed(target_id, False); await message.reply_text(f"🚫 **User `{target_id}` block!**")
        except: await message.reply_text("❌ Galat ID.")
    else: await message.reply_text("❌ Format: `/blocktip <ID>`")

@app.on_message(filters.command("tip1") & filters.user(ADMIN_ID))
async def tip1_cmd(client, message):
    args = message.text.split()
    if message.reply_to_message:
        target_id = message.reply_to_message.from_user.id
        set_tip_allowed(target_id, True); await message.reply_text(f"✅ **User `{target_id}` unblock!**")
    elif len(args) == 2:
        try: target_id = int(args[1]); set_tip_allowed(target_id, True); await message.reply_text(f"✅ **User `{target_id}` unblock!**")
        except: await message.reply_text("❌ Galat ID.")
    else: await message.reply_text("❌ Format: `/tip1 <ID>`")

@app.on_message(filters.command("admin") & filters.user(ADMIN_ID))
async def admin_command(client, message):
    await message.reply_text("👑 **Admin Panel**", reply_markup=InlineKeyboardMarkup(admin_menu_buttons()))

# ---------- CALLBACKS ----------
@app.on_callback_query()
async def callbacks(client, query):
    uid = query.from_user.id
    data = query.data

    if data.startswith("admin_") and uid != ADMIN_ID:
        await query.answer("❌ Sirf Admin!", show_alert=True); return

    if data == "check_balance":
        await query.answer(f"💰 Balance: ₹{get_bal(uid)}", show_alert=True)
    elif data == "support":
        user_states[uid] = {"action": "support_ticket"}
        await query.message.edit_text("🆘 **Support**\n\nProblem type karein:")
    elif data == "admin_add_bal":
        user_states[uid] = {"action": "admin_add_bal_uid"}
        await query.message.edit_text("📝 **User ID type karein:**")
    elif data == "admin_broadcast":
        user_states[uid] = {"action": "admin_broadcast_msg"}
        await query.message.edit_text("📢 **Broadcast msg type karein:**")
    elif data == "admin_users":
        conn = get_db(); cur = conn.cursor(); cur.execute("SELECT user_id, balance FROM users"); users = cur.fetchall(); conn.close()
        text = f"👥 **Total Users: {len(users)}**\n\n"
        for u in users[:20]: text += f"ID: `{u[0]}` | Bal: ₹{u[1]}\n"
        await query.message.edit_text(text, reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Back", callback_data="admin_back")]]))
    elif data == "admin_pending":
        conn = get_db(); cur = conn.cursor(); cur.execute("SELECT user_id, amount FROM withdraws WHERE status='Pending'"); withdraws = cur.fetchall(); conn.close()
        if not withdraws:
            await query.message.edit_text("✅ Koi pending withdraw nahi.", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Back", callback_data="admin_back")]])); return
        text = "⏳ **Pending Withdraws:**\n\n"; buttons = []
        for w in withdraws:
            text += f"User: `{w[0]}` | Amt: ₹{w[1]}\n"
            buttons.append([InlineKeyboardButton(f"✅ Approve {w[1]}", callback_data=f"w_app_{w[0]}_{w[1]}")])
        buttons.append([InlineKeyboardButton("🔙 Back", callback_data="admin_back")])
        await query.message.edit_text(text, reply_markup=InlineKeyboardMarkup(buttons))
    elif data == "admin_back":
        user_states.pop(uid, None)
        await query.message.edit_text("👑 **Admin Panel**", reply_markup=InlineKeyboardMarkup(admin_menu_buttons()))
    elif data == "play_menu":
        user_states.pop(uid, None)
        await query.message.edit_text(f"🎮 **Game Menu**\n\n💰 Balance: ₹{get_bal(uid)}\n\nGame chunein:", reply_markup=InlineKeyboardMarkup(game_menu_buttons()))
    elif data.startswith("game_"):
        game_type = data.split("_")[1]
        user_states[uid] = {"action": "bet_amount_input", "game": game_type}
        game_name = {"dice": "🎲 Dice", "dart": "🎯 Dart", "plane": "✈️ Air Plane", "chicken": "🐔 Chicken Road"}.get(game_type, "Game")
        await query.message.edit_text(f"{game_name}\n\n💰 Balance: ₹{get_bal(uid)}\n\n**Bet amount type karein:**")

    # ---------- AIRPLANE (40% WIN, 60% LOSS, MAX 2.8x) ----------
    elif data.startswith("plane_start_"):
        amt = float(data.split("_")[2])
        if get_bal(uid) < amt: await query.answer("❌ Balance kam!", show_alert=True); return
        update_bal(uid, -amt)
        
        # 60% loss logic, 40% win
        if random.random() < 0.60: 
            multiplier = round(random.uniform(1.10, 2.2), 2) # Jaldi crash
        else: 
            multiplier = round(random.uniform(2.2, 2.8), 2) # 2.8x tak jayega

        active_flights[uid] = {"multiplier": multiplier, "status": "flying", "amt": amt}
        await query.message.edit_text(f"✈️ **Plane Ud Raha Hai...**\n\n💰 **Bet:** ₹{amt}\n📈 **Multiplier:** 1.0x", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("💰 CASHOUT (1.0x)", callback_data="plane_cashout")]]))
        
        curr_multi = 1.0
        while curr_multi < multiplier:
            await asyncio.sleep(0.5) 
            if uid not in active_flights or active_flights[uid]["status"] != "flying": return 
            curr_multi += 0.15
            if curr_multi >= multiplier: curr_multi = multiplier; break
            if uid in active_flights:
                try: await query.message.edit_text(f"✈️ **Plane Ud Raha Hai...**\n\n💰 **Bet:** ₹{amt}\n📈 **Multiplier:** {curr_multi:.2f}x", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton(f"💰 CASHOUT ({curr_multi:.2f}x)", callback_data="plane_cashout")]]))
                except: pass
        if uid in active_flights and active_flights[uid]["status"] == "flying":
            active_flights[uid]["status"] = "crashed"
            await query.message.edit_text(f"💥 **Crash!**\n\n📉 **At:** {multiplier:.2f}x\n❌ **Aap Haare!**\n💸 ₹{amt} kate.", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Back", callback_data="play_menu")]]))
            del active_flights[uid]

    elif data == "plane_cashout":
        if uid not in active_flights or active_flights[uid]["status"] != "flying": await query.answer("❌ Game khatam!", show_alert=True); return
        active_flights[uid]["status"] = "cashed_out"; amt = active_flights[uid]["amt"]
        try: curr_multi = float(query.message.text.split("Multiplier:** ")[1].split("x")[0])
        except: curr_multi = 1.1
        final_win = amt * curr_multi
        update_bal(uid, final_win)
        await query.message.edit_text(f"✅ **Cashout!**\n\n📈 **Multiplier:** {curr_multi:.2f}x\n💵 **Win:** ₹{final_win:.2f}", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Back", callback_data="play_menu")]]))
        del active_flights[uid]

    # ---------- CHICKEN ROAD (40% WIN, 60% LOSS, MAX 2.8x) ----------
    elif data.startswith("chicken_start_"):
        amt = float(data.split("_")[2])
        if get_bal(uid) < amt: await query.answer("❌ Balance kam!", show_alert=True); return
        update_bal(uid, -amt)
        
        if random.random() < 0.60: 
            multiplier = round(random.uniform(1.10, 2.2), 2)
        else: 
            multiplier = round(random.uniform(2.2, 2.8), 2)

        active_chickens[uid] = {"multiplier": multiplier, "status": "running", "amt": amt}
        await query.message.edit_text(f"🐔 **Chicken Bhag Raha Hai...**\n\n💰 **Bet:** ₹{amt}\n📈 **Multiplier:** 1.0x", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("💰 CASHOUT (1.0x)", callback_data="chicken_cashout")]]))
        
        curr_multi = 1.0
        while curr_multi < multiplier:
            await asyncio.sleep(0.5) 
            if uid not in active_chickens or active_chickens[uid]["status"] != "running": return 
            curr_multi += 0.15
            if curr_multi >= multiplier: curr_multi = multiplier; break
            if uid in active_chickens:
                try: await query.message.edit_text(f"🐔 **Chicken Bhag Raha Hai...**\n\n💰 **Bet:** ₹{amt}\n📈 **Multiplier:** {curr_multi:.2f}x", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton(f"💰 CASHOUT ({curr_multi:.2f}x)", callback_data="chicken_cashout")]]))
                except: pass
        if uid in active_chickens and active_chickens[uid]["status"] == "running":
            active_chickens[uid]["status"] = "crashed"
            await query.message.edit_text(f"🚗 **Car aa gayi!**\n\n📉 **At:** {multiplier:.2f}x\n❌ **Aap Haare!**\n💸 ₹{amt} kate.", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Back", callback_data="play_menu")]]))
            del active_chickens[uid]

    elif data == "chicken_cashout":
        if uid not in active_chickens or active_chickens[uid]["status"] != "running": await query.answer("❌ Game khatam!", show_alert=True); return
        active_chickens[uid]["status"] = "cashed_out"; amt = active_chickens[uid]["amt"]
        try: curr_multi = float(query.message.text.split("Multiplier:** ")[1].split("x")[0])
        except: curr_multi = 1.1
        final_win = amt * curr_multi
        update_bal(uid, final_win)
        await query.message.edit_text(f"✅ **Cashout!**\n\n📈 **Multiplier:** {curr_multi:.2f}x\n💵 **Win:** ₹{final_win:.2f}", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Back", callback_data="play_menu")]]))
        del active_chickens[uid]

    # ---------- DICE (40% WIN, 60% LOSS) ----------
    elif data in ["roll_s", "roll_b"]:
        if uid not in user_states or "bet_amt" not in user_states[uid]:
            await query.answer("❌ Pehle amount chunein!", show_alert=True); return
        amt = user_states[uid]["bet_amt"]
        
        # 60% loss logic
        if random.random() < 0.60:
            if data.split("_")[1] == "s": val = random.choice([4, 5, 6])
            else: val = random.choice([1, 2, 3])
        else:
            if data.split("_")[1] == "s": val = random.choice([1, 2, 3])
            else: val = random.choice([4, 5, 6])

        is_win = (data.split("_")[1] == ("s" if val <= 3 else "b"))

        if is_win:
            win_amt = amt * 2.5
            update_bal(uid, win_amt)
            msg = f"🏆 **Dice: {val}**\n\n🎉 **{query.from_user.first_name} Jeet Gaya!**\n💰 **2.5x:** ₹{win_amt:.2f} add hue."
        else:
            update_bal(uid, -amt)
            msg = f"❌ **Dice: {val}**\n\n😔 **{query.from_user.first_name} Haar Gaya!**\n💸 ₹{amt} kate."
        new_bal = get_bal(uid)
        await dice_msg.reply_text(f"{msg}\n\n💰 **Balance: ₹{new_bal}**", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Back", callback_data="play_menu")]]))
        if uid in user_states: del user_states[uid]

    # ---------- DART (40% WIN, 60% LOSS) ----------
    elif data in ["dart_high", "dart_low"]:
        if uid not in user_states or "bet_amt" not in user_states[uid]:
            await query.answer("❌ Pehle amount chunein!", show_alert=True); return
        amt = user_states[uid]["bet_amt"]
        
        if random.random() < 0.60:
            if data.split("_")[1] == "high": val = random.choice([1, 2, 3])
            else: val = random.choice([4, 5, 6])
        else:
            if data.split("_")[1] == "high": val = random.choice([4, 5, 6])
            else: val = random.choice([1, 2, 3])

        is_win = (data.split("_")[1] == ("high" if val >= 4 else "low"))

        if is_win:
            win_amt = amt * 2.5
            update_bal(uid, win_amt)
            msg = f"🎯 **Dart: {val}**\n\n🎉 **{query.from_user.first_name} Jeet Gaya!**\n💰 **2.5x:** ₹{win_amt:.2f} add hue."
        else:
            update_bal(uid, -amt)
            msg = f"❌ **Dart: {val}**\n\n😔 **{query.from_user.first_name} Haar Gaya!**\n💸 ₹{amt} kate."
        new_bal = get_bal(uid)
        await dart_msg.reply_text(f"{msg}\n\n💰 **Balance: ₹{new_bal}**", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Back", callback_data="play_menu")]]))
        if uid in user_states: del user_states[uid]

    elif data == "back":
        user_states.pop(uid, None)
        await query.message.edit_text(f"🎲 **Betting Game**\n\n💰 Balance: ₹{get_bal(uid)}\n\nOption chunein:", reply_markup=InlineKeyboardMarkup(main_menu_buttons()))

    elif data == "history":
        conn = get_db(); cur = conn.cursor(); cur.execute("SELECT amount, status FROM withdraws WHERE user_id=%s ORDER BY id DESC LIMIT 5", (uid,)); history = cur.fetchall(); conn.close()
        if not history:
            await query.message.edit_text("📜 Koi history nahi.", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Back", callback_data="back")]])); return
        text = "📜 **Withdraw History:**\n\n"
        for h in history: text += f"₹{h[0]} - **{h[1]}**\n"
        await query.message.edit_text(text, reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Back", callback_data="back")]]))

    elif data == "deposit":
        user_states[uid] = {"action": "deposit_amount"}
        await query.message.edit_text("💰 **Deposit**\n\nKitne rupaye add karne hain? (Sirf number):")

    elif data == "withdraw":
        bal = get_bal(uid)
        if bal <= 0: await query.answer("❌ Balance 0!", show_alert=True); return
        user_states[uid] = {"action": "withdraw_amount"}
        await query.message.edit_text(f"💸 **Withdraw**\n\n💰 Balance: ₹{bal}\n\nKitne rupaye withdraw karne hain? (Sirf number):")

    elif data.startswith("w_app_"):
        if uid != ADMIN_ID: return
        _, t_uid, amt = data.split("_"); t_uid = int(t_uid); amt = float(amt)
        update_bal(t_uid, amt)
        conn = get_db(); cur = conn.cursor(); cur.execute("UPDATE withdraws SET status='Success' WHERE user_id=%s AND amount=%s AND status='Pending'", (t_uid, amt)); conn.commit(); conn.close()
        await query.message.edit_text(f"✅ Approved ₹{amt} for `{t_uid}`.")

    elif data.startswith("approve_") or data.startswith("reject_"):
        if uid != ADMIN_ID: return
        action, t_uid, amt = data.split("_"); t_uid = int(t_uid); amt = float(amt)
        if action == "approve":
            update_bal(t_uid, amt)
            conn = get_db(); cur = conn.cursor(); cur.execute("UPDATE withdraws SET status='Success' WHERE user_id=%s AND amount=%s AND status='Pending'", (t_uid, abs(amt))); conn.commit(); conn.close()
            await query.message.edit_text(f"✅ Approved!")
        else:
            conn = get_db(); cur = conn.cursor(); cur.execute("UPDATE withdraws SET status='Rejected' WHERE user_id=%s AND amount=%s AND status='Pending'", (t_uid, abs(amt))); conn.commit(); conn.close()
            await query.message.edit_text(f"❌ Rejected!")

# ---------- TEXT HANDLER ----------
@app.on_message(filters.text & ~filters.command(["start", "admin", "tip", "blocktip", "btip", "tip1", "balance", "bal", "resetall", "reset"]))
async def handle_text(client, message):
    uid = message.from_user.id
    text = message.text.strip()
    if uid not in user_states: return
    state = user_states[uid].get("action")

    if state == "bet_amount_input":
        try:
            amt = float(text)
            if amt <= 0: await message.reply_text("❌ Amount 0 se zyada."); return
            if amt > get_bal(uid): await message.reply_text(f"❌ Balance kam hai."); return
            
            game_type = user_states[uid].get("game", "dice")
            user_states[uid]["bet_amt"] = amt
            
            if game_type == "dice":
                buttons = [[InlineKeyboardButton("🔴 Small (1-3)", callback_data="roll_s"), InlineKeyboardButton("🟢 Big (4-6)", callback_data="roll_b")], [InlineKeyboardButton("🔙 Back", callback_data="play_menu")]]
                text_msg = f"🎲 **Dice Bet: ₹{amt}**\n\nSmall ya Big chunein:"
            elif game_type == "dart":
                buttons = [[InlineKeyboardButton("🎯 Low (1-3)", callback_data="dart_low"), InlineKeyboardButton("🎯 High (4-6)", callback_data="dart_high")], [InlineKeyboardButton("🔙 Back", callback_data="play_menu")]]
                text_msg = f"🎯 **Dart Bet: ₹{amt}**\n\nLow ya High chunein:"
            elif game_type == "plane":
                buttons = [[InlineKeyboardButton("✈️ Start Flight", callback_data=f"plane_start_{amt}")], [InlineKeyboardButton("🔙 Back", callback_data="play_menu")]]
                text_msg = f"✈️ **Plane Bet: ₹{amt}**\n\nStart karein aur cashout karein!"
            elif game_type == "chicken":
                buttons = [[InlineKeyboardButton("🐔 Start Running", callback_data=f"chicken_start_{amt}")], [InlineKeyboardButton("🔙 Back", callback_data="play_menu")]]
                text_msg = f"🐔 **Chicken Bet: ₹{amt}**\n\nStart karein aur cashout karein!"

            await message.reply_text(text_msg, reply_markup=InlineKeyboardMarkup(buttons))
        except: await message.reply_text("❌ Galat number.")

    elif state == "support_ticket":
        user_mention = f"@{message.from_user.username}" if message.from_user.username else message.from_user.first_name
        try: await client.send_message(ADMIN_ID, f"🚨 **Ticket**\n👤 {user_mention}\n🆔 `{uid}`\n📝 {text}")
        except: pass
        await message.reply_text("✅ Sent to Admin!"); del user_states[uid]

    elif state == "admin_add_bal_uid":
        try:
            target = int(text); user_states[uid] = {"action": "admin_add_bal_amt", "target": target}
            await message.reply_text(f"User `{target}` ko kitne rupaye?")
        except: await message.reply_text("❌ Galat ID.")

    elif state == "admin_add_bal_amt":
        try:
            amt = float(text); target = user_states[uid]["target"]
            update_bal(target, amt); await message.reply_text(f"✅ `{target}` ko ₹{amt} de diye.")
            try: await client.send_message(target, f"🎁 Admin ne ₹{amt} diye.")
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
