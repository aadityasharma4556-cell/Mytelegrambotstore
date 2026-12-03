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
UPDATE_CHANNEL_LINK = "@BETING_KING_01" 
UPDATE_CHANNEL = "@BETING_KING_01"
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
        cur = conn.cursor()
        cur.execute('''CREATE TABLE IF NOT EXISTS users (user_id BIGINT PRIMARY KEY, balance REAL DEFAULT 0, upi TEXT DEFAULT '')''')
        cur.execute('''CREATE TABLE IF NOT EXISTS withdraws (id SERIAL PRIMARY KEY, user_id BIGINT, amount REAL, status TEXT DEFAULT 'Pending')''')
        conn.commit()
        conn.close()
        print("Database initialized successfully.")

def get_bal(uid):
    if uid == ADMIN_ID: return 9999999.0
    conn = get_db()
    if not conn: return 0.0
    cur = conn.cursor()
    cur.execute("SELECT balance FROM users WHERE user_id=%s", (uid,))
    res = cur.fetchone()
    conn.close()
    return res[0] if res else 0.0

def update_bal(uid, amt):
    if uid == ADMIN_ID: return
    conn = get_db()
    if not conn: return
    cur = conn.cursor()
    cur.execute("INSERT INTO users (user_id) VALUES (%s) ON CONFLICT (user_id) DO NOTHING", (uid,))
    cur.execute("UPDATE users SET balance = balance + %s WHERE user_id=%s", (amt, uid))
    conn.commit()
    conn.close()

def set_upi(uid, upi):
    conn = get_db()
    if not conn: return
    cur = conn.cursor()
    cur.execute("INSERT INTO users (user_id) VALUES (%s) ON CONFLICT (user_id) DO NOTHING", (uid,))
    cur.execute("UPDATE users SET upi=%s WHERE user_id=%s", (upi, uid))
    conn.commit()
    conn.close()

init_db()

# ================= BOT LOGIC =================
app = Client("my_bot", api_id=API_ID, api_hash=API_HASH, bot_token=BOT_TOKEN, in_memory=True)
user_states = {}
active_flights = {} # Airplane ke liye active games track karne ko

# ---------- BUTTONS ----------
def main_menu_buttons():
    return [
        [InlineKeyboardButton("🎮 Play Games", callback_data="play_menu")],
        [InlineKeyboardButton("💰 Deposit", callback_data="deposit"), InlineKeyboardButton("💸 Withdraw", callback_data="withdraw")],
        [InlineKeyboardButton("📢 Update Channel", url=UPDATE_CHANNEL_LINK)],
        [InlineKeyboardButton("📜 Withdraw History", callback_data="history")],
        [InlineKeyboardButton("🆘 Support (SOS)", callback_data="support")]
    ]

def game_menu_buttons():
    return [
        [InlineKeyboardButton("🎲 Dice Game", callback_data="game_dice")],
        [InlineKeyboardButton("🎯 Dart Game", callback_data="game_dart"), InlineKeyboardButton("🏀 Basketball", callback_data="game_ball")],
        [InlineKeyboardButton("✈️ Air Plane (Aviator)", callback_data="game_plane")],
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
    update_bal(uid, 0)
    bal = get_bal(uid)
    await message.reply_text(
        f"🎲 **Betting Game**\n\n💰 Balance: ₹{bal}\n\nOption chunein:",
        reply_markup=InlineKeyboardMarkup(main_menu_buttons())
    )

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
        await query.answer("❌ Yeh sirf Admin ke liye hai!", show_alert=True)
        return

    # ---------- SUPPORT ----------
    if data == "support":
        user_states[uid] = {"action": "support_ticket"}
        await query.message.edit_text("🆘 **Support**\n\nKripya apni problem type karein. Aapka message direct Admin ko jayega.")

    # ---------- ADMIN ACTIONS ----------
    elif data == "admin_add_bal":
        user_states[uid] = {"action": "admin_add_bal_uid"}
        await query.message.edit_text("📝 Kis user ko balance dena hai? **User ID** type karein:")

    elif data == "admin_broadcast":
        user_states[uid] = {"action": "admin_broadcast_msg"}
        await query.message.edit_text("📢 Broadcast message type karein:")

    elif data == "admin_users":
        conn = get_db(); cur = conn.cursor()
        cur.execute("SELECT user_id, balance FROM users")
        users = cur.fetchall(); conn.close()
        text = f"👥 **Total Users: {len(users)}**\n\n"
        for u in users[:20]: text += f"ID: `{u[0]}` | Bal: ₹{u[1]}\n"
        await query.message.edit_text(text, reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Back", callback_data="admin_back")]]))

    elif data == "admin_pending":
        conn = get_db(); cur = conn.cursor()
        cur.execute("SELECT user_id, amount FROM withdraws WHERE status='Pending'")
        withdraws = cur.fetchall(); conn.close()
        if not withdraws:
            await query.message.edit_text("✅ Koi pending withdraw nahi.", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Back", callback_data="admin_back")]]))
            return
        text = "⏳ **Pending Withdraws:**\n\n"
        buttons = []
        for w in withdraws:
            text += f"User: `{w[0]}` | Amt: ₹{w[1]}\n"
            buttons.append([InlineKeyboardButton(f"✅ Approve {w[1]} ({w[0]})", callback_data=f"w_app_{w[0]}_{w[1]}")])
        buttons.append([InlineKeyboardButton("🔙 Back", callback_data="admin_back")])
        await query.message.edit_text(text, reply_markup=InlineKeyboardMarkup(buttons))

    elif data == "admin_back":
        await query.message.edit_text("👑 **Admin Panel**\n\nKya karna hai?", reply_markup=InlineKeyboardMarkup(admin_menu_buttons()))

    # ---------- GAME MENU ----------
    elif data == "play_menu":
        bal = get_bal(uid)
        await query.message.edit_text(
            f"🎮 **Game Menu**\n\n💰 Balance: ₹{bal}\n\nKaunsa game khelna hai?",
            reply_markup=InlineKeyboardMarkup(game_menu_buttons())
        )

    # ---------- GAME SELECTION ----------
    elif data.startswith("game_"):
        game_type = data.split("_")[1]
        bal = get_bal(uid)
        
        user_states[uid] = {"action": "bet_amount_input", "game": game_type}
        game_name = {"dice": "🎲 Dice Game", "dart": "🎯 Dart Game", "ball": "🏀 Basketball", "plane": "✈️ Air Plane"}.get(game_type, "Game")
        
        await query.message.edit_text(
            f"{game_name}\n\n💰 Balance: ₹{bal}\n\n"
            f"**Apna bet amount type karein** (koi bhi amount):"
        )

    # ---------- AIRPLANE START LOGIC ----------
    elif data.startswith("plane_start_"):
        amt = float(data.split("_")[2])
        bal = get_bal(uid)
        if bal < amt:
            await query.answer("❌ Balance kam hai!", show_alert=True)
            return
            
        update_bal(uid, -amt) # Bet amount pehle hi kaat liya
        multiplier = round(random.uniform(1.1, 3.5), 2)
        active_flights[uid] = {"multiplier": multiplier, "status": "flying", "amt": amt}
        
        await query.message.edit_text(
            f"✈️ **Plane Ud Raha Hai...**\n\n💰 **Bet:** ₹{amt}\n📈 **Current Multiplier:** 1.0x\n\n"
            f"Jaldi se CASHOUT dabayein!",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("💰 CASHOUT (1.0x)", callback_data="plane_cashout")]])
        )
        
        # Animation/Update loop
        curr_multi = 1.0
        while curr_multi < multiplier:
            await asyncio.sleep(1.5) # Har 1.5 second me update hoga
            if uid not in active_flights or active_flights[uid]["status"] != "flying":
                return # Agar cashout kar liya toh loop break
            
            curr_multi += 0.2
            if curr_multi >= multiplier:
                curr_multi = multiplier
                break
                
            if uid in active_flights:
                try:
                    await query.message.edit_text(
                        f"✈️ **Plane Ud Raha Hai...**\n\n💰 **Bet:** ₹{amt}\n📈 **Current Multiplier:** {curr_multi:.2f}x\n\n"
                        f"Jaldi se CASHOUT dabayein!",
                        reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton(f"💰 CASHOUT ({curr_multi:.2f}x)", callback_data="plane_cashout")]])
                    )
                except: pass # Agar message edit fail ho toh ignore
        
        # Agar yaha tak aaya matlab plane crash ho gaya
        if uid in active_flights and active_flights[uid]["status"] == "flying":
            active_flights[uid]["status"] = "crashed"
            await query.message.edit_text(
                f"💥 **Plane Crash Ho Gaya!**\n\n📉 **Crash Multiplier:** {multiplier:.2f}x\n\n❌ Aapne cashout nahi kiya.\n💸 ₹{amt} ka nuksan hua.",
                reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Back to Games", callback_data="play_menu")]])
            )
            del active_flights[uid]

    # ---------- AIRPLANE CASHOUT LOGIC ----------
    elif data == "plane_cashout":
        if uid not in active_flights or active_flights[uid]["status"] != "flying":
            await query.answer("❌ Yeh game khatam ho chuka hai ya aapne cashout kar liya!", show_alert=True)
            return
            
        # User ne cashout kar liya
        active_flights[uid]["status"] = "cashed_out"
        amt = active_flights[uid]["amt"]
        
        # Abhi ka multiplier nikalne ke liye (message se read kar sakte hain, ya logic se)
        # Kyunki loop ruk gaya hai, hum current multiplier calculate karenge
        # Simple way: text se extract karlo
        try:
            text = query.message.text
            curr_multi = float(text.split("Multiplier:** ")[1].split("x")[0])
        except:
            curr_multi = 1.1
        
        total_win = amt * curr_multi
        
        # COMMISSION LOGIC
        if amt < 10:
            commission = 1
        else:
            commission = 2
            
        final_win = total_win - commission
        if final_win < 0: final_win = 0
        
        update_bal(uid, final_win)
        
        await query.message.edit_text(
            f"✅ **Cashout Successful!**\n\n📈 **Multiplier:** {curr_multi:.2f}x\n💰 **Bet:** ₹{amt}\n💵 **Total Win:** ₹{final_win:.2f}\n*(Commission: ₹{commission} kata gaya)*",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Back to Games", callback_data="play_menu")]])
        )
        
        # Channel Update
        try:
            user_mention = f"@{query.from_user.username}" if query.from_user.username else query.from_user.first_name
            await client.send_message(UPDATE_CHANNEL,
                f"✈️ **Air Plane Result**\n\n"
                f"👤 **Player:** {user_mention}\n"
                f"💰 **Bet:** ₹{amt}\n"
                f"📈 **Cashout:** {curr_multi:.2f}x\n"
                f"🏆 **Result:** Jeeta\n"
                f"💵 **Amount:** ₹{final_win:.2f}")
        except: pass
        
        del active_flights[uid]

    # ---------- OTHER GAME RESULT LOGIC ----------
    elif data in ["roll_s", "roll_b", "hit_high", "hit_low", "ball_high", "ball_low"]:
        if uid not in user_states or "bet_amt" not in user_states[uid]:
            await query.answer("❌ Pehle amount chunein!", show_alert=True)
            return
        
        amt = user_states[uid]["bet_amt"]
        game_type = user_states[uid].get("game", "dice")

        if game_type == "dice":
            dice_msg = await client.send_dice(chat_id=query.message.chat.id, emoji="🎲")
            val = dice_msg.dice.value
            res = "s" if val <= 3 else "b"
            is_win = (data.split("_")[1] == res)
            win_text = "Small" if data.split("_")[1] == "s" else "Big"

        elif game_type == "dart":
            dice_msg = await client.send_dice(chat_id=query.message.chat.id, emoji="🎯")
            val = dice_msg.dice.value
            res = "high" if val >= 4 else "low"
            is_win = (data.split("_")[1] == res)
            win_text = "High (4-6)" if data.split("_")[1] == "high" else "Low (1-3)"

        else: # basketball
            dice_msg = await client.send_dice(chat_id=query.message.chat.id, emoji="🏀")
            val = dice_msg.dice.value
            res = "high" if val >= 4 else "low"
            is_win = (data.split("_")[1] == res)
            win_text = "High (4-5)" if data.split("_")[1] == "high" else "Low (1-3)"

        if is_win:
            if amt < 10:
                commission = 1
            else:
                commission = 2
            
            win_amt = (amt * 2) - commission
            update_bal(uid, win_amt)
            
            msg = f"🏆 **Result: {val}**\n\n🎉 **{query.from_user.first_name} Jeet Gaya!**\n💰 ₹{win_amt} add hue.\n*(Commission: ₹{commission} kata gaya)*"
            status_msg = "Jeeta"
            amount_final = win_amt
        else:
            update_bal(uid, -amt)
            msg = f"❌ **Result: {val}**\n\n😔 **{query.from_user.first_name} Haar Gaya!**\n💸 ₹{amt} kate."
            status_msg = "Haara"
            amount_final = -amt

        try:
            user_mention = f"@{query.from_user.username}" if query.from_user.username else query.from_user.first_name
            game_name = {"dice": "🎲 Dice", "dart": "🎯 Dart", "ball": "🏀 Basketball"}.get(game_type, "Game")
            await client.send_message(UPDATE_CHANNEL,
                f"{game_name} **Result**\n\n"
                f"👤 **Player:** {user_mention}\n"
                f"💰 **Bet:** ₹{amt}\n"
                f"🎯 **Choice:** {win_text}\n"
                f"🏆 **Result:** {status_msg}\n"
                f"💵 **Amount:** ₹{amount_final}")
        except Exception as e:
            print(f"Channel Error: {e}")

        new_bal = get_bal(uid)
        await dice_msg.reply_text(
            f"{msg}\n\n💰 **New Balance: ₹{new_bal}**",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Back to Games", callback_data="play_menu")]])
        )
        if uid in user_states: del user_states[uid]

    elif data == "back":
        bal = get_bal(uid)
        await query.message.edit_text(
            f"🎲 **Betting Game**\n\n💰 Balance: ₹{bal}\n\nOption chunein:",
            reply_markup=InlineKeyboardMarkup(main_menu_buttons())
        )

    elif data == "history":
        conn = get_db(); cur = conn.cursor()
        cur.execute("SELECT amount, status FROM withdraws WHERE user_id=%s ORDER BY id DESC LIMIT 5", (uid,))
        history = cur.fetchall(); conn.close()
        if not history:
            await query.message.edit_text("📜 Koi history nahi.", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Back", callback_data="back")]]))
            return
        text = "📜 **Withdraw History:**\n\n"
        for h in history: text += f"₹{h[0]} - **{h[1]}**\n"
        await query.message.edit_text(text, reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Back", callback_data="back")]]))

    elif data == "deposit":
        user_states[uid] = {"action": "deposit_amount"}
        await query.message.edit_text("💰 **Deposit**\n\nKitne rupaye add karne hain? (Sirf number type karein):")

    elif data == "withdraw":
        bal = get_bal(uid)
        if bal <= 0:
            await query.answer("❌ Balance 0 hai, withdraw nahi kar sakte!", show_alert=True)
            return
        user_states[uid] = {"action": "withdraw_amount"}
        await query.message.edit_text(f"💸 **Withdraw**\n\n💰 Balance: ₹{bal}\n\nKitne rupaye withdraw karne hain? (Sirf number):")

    elif data.startswith("w_app_"):
        if uid != ADMIN_ID: return
        _, t_uid, amt = data.split("_")
        t_uid = int(t_uid); amt = float(amt)
        update_bal(t_uid, amt)
        conn = get_db(); cur = conn.cursor()
        cur.execute("UPDATE withdraws SET status='Success' WHERE user_id=%s AND amount=%s AND status='Pending'", (t_uid, amt))
        conn.commit(); conn.close()
        await query.message.edit_text(f"✅ Approved ₹{amt} for `{t_uid}`.")
        try: await client.send_message(t_uid, f"✅ Aapki ₹{amt} withdraw approve ho gayi!")
        except: pass

    elif data.startswith("approve_") or data.startswith("reject_"):
        if uid != ADMIN_ID: return
        action, t_uid, amt = data.split("_")
        t_uid = int(t_uid); amt = float(amt)
        if action == "approve":
            update_bal(t_uid, amt)
            conn = get_db(); cur = conn.cursor()
            cur.execute("UPDATE withdraws SET status='Success' WHERE user_id=%s AND amount=%s AND status='Pending'", (t_uid, abs(amt)))
            conn.commit(); conn.close()
            await query.message.edit_text(f"✅ Approved! `{t_uid}` ka balance ₹{amt} badha.")
            try: await client.send_message(t_uid, f"✅ Request approve! ₹{amt} add hue.")
            except: pass
        else:
            conn = get_db(); cur = conn.cursor()
            cur.execute("UPDATE withdraws SET status='Rejected' WHERE user_id=%s AND amount=%s AND status='Pending'", (t_uid, abs(amt)))
            conn.commit(); conn.close()
            await query.message.edit_text(f"❌ Rejected!")
            try: await client.send_message(t_uid, f"❌ Request reject ho gayi.")
            except: pass

# ---------- TEXT HANDLER ----------
@app.on_message(filters.text & ~filters.command(["start", "admin"]))
async def handle_text(client, message):
    uid = message.from_user.id
    text = message.text.strip()
    if uid not in user_states: return
    state = user_states[uid].get("action")

    if state == "bet_amount_input":
        try:
            amt = float(text)
            if amt <= 0:
                await message.reply_text("❌ Amount 0 se zyada hona chahiye.")
                return
            bal = get_bal(uid)
            if amt > bal:
                await message.reply_text(f"❌ Balance kam hai. Aapke paas ₹{bal} hai.")
                return
            
            game_type = user_states[uid].get("game", "dice")
            user_states[uid]["bet_amt"] = amt
            
            if game_type == "dice":
                buttons = [
                    [InlineKeyboardButton("🔴 Small (1-3)", callback_data="roll_s"), InlineKeyboardButton("🟢 Big (4-6)", callback_data="roll_b")],
                    [InlineKeyboardButton("🔙 Back", callback_data="play_menu")]
                ]
                text_msg = f"🎲 **Dice Bet: ₹{amt}**\n\nSmall ya Big chunein:"
            elif game_type == "dart":
                buttons = [
                    [InlineKeyboardButton("🎯 Low (1-3)", callback_data="hit_low"), InlineKeyboardButton("🎯 High (4-6)", callback_data="hit_high")],
                    [InlineKeyboardButton("🔙 Back", callback_data="play_menu")]
                ]
                text_msg = f"🎯 **Dart Bet: ₹{amt}**\n\nLow ya High target chunein:"
            elif game_type == "plane":
                # Airplane game ke liye alag button
                buttons = [
                    [InlineKeyboardButton("✈️ Start Flight", callback_data=f"plane_start_{amt}")],
                    [InlineKeyboardButton("🔙 Back", callback_data="play_menu")]
                ]
                text_msg = f"✈️ **Air Plane Bet: ₹{amt}**\n\nFlight start karne ke liye neeche click karein. Jaldi cashout karna!"
            else:
                buttons = [
                    [InlineKeyboardButton("🏀 Low (1-3)", callback_data="ball_low"), InlineKeyboardButton("🏀 High (4-5)", callback_data="ball_high")],
                    [InlineKeyboardButton("🔙 Back", callback_data="play_menu")]
                ]
                text_msg = f"🏀 **Basketball Bet: ₹{amt}**\n\nLow ya High target chunein:"

            await message.reply_text(text_msg, reply_markup=InlineKeyboardMarkup(buttons))
        except:
            await message.reply_text("❌ Galat number. Sirf number type karein.")

    elif state == "support_ticket":
        user_mention = f"@{message.from_user.username}" if message.from_user.username else message.from_user.first_name
        try:
            await client.send_message(ADMIN_ID,
                f"🚨 **New Support Ticket**\n\n👤 {user_mention}\n🆔 `{uid}`\n\n📝 {text}\n\n👉 *Reply karne ke liye is message par long press karke Reply karein.*")
            await message.reply_text("✅ Admin ko bhej diya. Jaldi reply karenge!")
        except Exception as e:
            await message.reply_text(f"❌ Error: {e}")
        del user_states[uid]

    # ... Baaki admin, deposit, withdraw ke handlers same rahenge ...
    elif state == "admin_add_bal_uid":
        try:
            target = int(text)
            user_states[uid] = {"action": "admin_add_bal_amt", "target": target}
            await message.reply_text(f"User `{target}` ko kitne rupaye? (Sirf number)")
        except: await message.reply_text("❌ Galat User ID.")

    elif state == "admin_add_bal_amt":
        try:
            amt = float(text)
            target = user_states[uid]["target"]
            update_bal(target, amt)
            await message.reply_text(f"✅ `{target}` ko ₹{amt} de diye.")
            try: await client.send_message(target, f"🎁 Admin ne aapko ₹{amt} diye hain.")
            except: pass
            del user_states[uid]
        except: await message.reply_text("❌ Galat amount.")

    elif state == "admin_broadcast_msg":
        conn = get_db(); cur = conn.cursor()
        cur.execute("SELECT user_id FROM users")
        users = cur.fetchall(); conn.close()
        success = 0
        for u in users:
            try:
                await client.send_message(u[0], text); success += 1
            except: pass
        await message.reply_text(f"✅ {success} users ko bhej diya.")
        del user_states[uid]

    elif state == "deposit_amount":
        try:
            amt = float(text)
            if amt <= 0:
                await message.reply_text("❌ Amount 0 se zyada hona chahiye."); return
            user_states[uid] = {"action": "deposit_utr", "amount": amt}
            qr_data = f"upi://pay?pa={ADMIN_UPI}&pn={PAYEE_NAME}&cu=INR&am={amt}"
            qr = qrcode.make(qr_data)
            bio = BytesIO(); bio.name = 'qr.png'; qr.save(bio, 'PNG'); bio.seek(0)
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
            amt = float(text)
            bal = get_bal(uid)
            if amt <= 0: await message.reply_text("❌ Amount 0 se zyada hona chahiye."); return
            if amt > bal: await message.reply_text(f"❌ Balance kam hai. Aapke paas ₹{bal} hai."); return
            user_states[uid] = {"action": "withdraw_upi", "amount": amt}
            await message.reply_text(f"💸 **Withdraw ₹{amt}**\n\nUPI ID type karein (jaise: name@paytm)")
        except: await message.reply_text("❌ Galat number.")

    elif state == "withdraw_upi":
        amt = user_states[uid]["amount"]
        if "@" in text and " " not in text:
            set_upi(uid, text)
            conn = get_db(); cur = conn.cursor()
            cur.execute("INSERT INTO withdraws (user_id, amount, status) VALUES (%s, %s, 'Pending')", (uid, amt))
            conn.commit(); conn.close()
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
