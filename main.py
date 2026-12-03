import os
import random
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

# ---------- BUTTONS ----------
def group_menu_buttons():
    return [
        [InlineKeyboardButton("🎮 Play Dice", callback_data="play_menu")],
        [InlineKeyboardButton("🆘 Support", callback_data="support")],
    ]

def private_menu_buttons():
    return [
        [InlineKeyboardButton("🎮 Play Dice", callback_data="play_menu")],
        [InlineKeyboardButton("💰 Deposit", callback_data="deposit"), InlineKeyboardButton("💸 Withdraw", callback_data="withdraw")],
        [InlineKeyboardButton("📜 Withdraw History", callback_data="history")],
        [InlineKeyboardButton("🆘 Support (SOS)", callback_data="support")]
    ]

def admin_menu_buttons():
    return [
        [InlineKeyboardButton("➕ Add Balance", callback_data="admin_add_bal"), InlineKeyboardButton("📢 Broadcast", callback_data="admin_broadcast")],
        [InlineKeyboardButton("👥 All Users", callback_data="admin_users"), InlineKeyboardButton("⏳ Pending Withdraws", callback_data="admin_pending")]
    ]

# ---------- START ----------
@app.on_message(filters.command("start") & filters.private)
async def start_private(client, message):
    uid = message.from_user.id
    update_bal(uid, 0)
    bal = get_bal(uid)
    await message.reply_text(
        f"🎲 **Dice Game**\n\n💰 Balance: ₹{bal}\n\nOption chunein:",
        reply_markup=InlineKeyboardMarkup(private_menu_buttons())
    )

@app.on_message(filters.command("start") & filters.group)
async def start_group(client, message):
    uid = message.from_user.id
    update_bal(uid, 0)
    bal = get_bal(uid)
    await message.reply_text(
        f"🎲 **Dice Game**\n\n"
        f"💰 **{message.from_user.first_name}** ka Balance: ₹{bal}\n\n"
        f"👇 Neeche se game khelein:",
        reply_markup=InlineKeyboardMarkup(group_menu_buttons())
    )

# ---------- ADMIN (DM ONLY) ----------
@app.on_message(filters.command("admin") & filters.private & filters.user(ADMIN_ID))
async def admin_command(client, message):
    await message.reply_text("👑 **Admin Panel**\n\nKya karna hai?", reply_markup=InlineKeyboardMarkup(admin_menu_buttons()))

# ---------- CALLBACKS ----------
@app.on_callback_query()
async def callbacks(client, query):
    uid = query.from_user.id
    data = query.data
    is_private = (query.message.chat.type == "private")

    # Admin buttons: only DM + only admin
    if data.startswith("admin_"):
        if not is_private or uid != ADMIN_ID:
            await query.answer("❌ Yeh sirf Admin DM mein kaam karta hai!", show_alert=True)
            return

    # Deposit/Withdraw/History group mein block
    if data in ["deposit", "withdraw", "history"] and not is_private:
        await query.answer("❌ Private chat mein karein!", show_alert=True)
        try:
            await client.send_message(uid, "💰 Deposit/Withdraw ke liye yahan karein: /start")
        except:
            pass
        return

    # ---------- SUPPORT ----------
    if data == "support":
        user_states[uid] = {"action": "support_ticket"}
        await query.message.edit_text(
            "🆘 **Support**\n\nKripya apni problem type karein. Aapka message direct Admin ko jayega."
        )

    # ---------- ADMIN ----------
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

    # ---------- DICE GAME ----------
    elif data == "play_menu":
        bal = get_bal(uid)
        buttons = [
            [InlineKeyboardButton("✏️ Custom Amount", callback_data="custom_bet")],
            [InlineKeyboardButton("🔙 Back", callback_data="back")]
        ]
        await query.message.edit_text(
            f"🎮 **Dice Game**\n\n💰 Balance: ₹{bal}\n\n"
            f"**Apna bet amount type karein** (koi bhi amount, no minimum):",
            reply_markup=InlineKeyboardMarkup(buttons)
        )
        # User ko text input mode mein daalo
        user_states[uid] = {"action": "bet_amount_input"}

    elif data == "custom_bet":
        bal = get_bal(uid)
        user_states[uid] = {"action": "bet_amount_input"}
        await query.message.edit_text(
            f"✏️ **Custom Bet**\n\n💰 Balance: ₹{bal}\n\n"
            f"Kitne rupaye ka bet lagana hai? **Sirf number type karein** (jaise: 7, 50, 100):"
        )

    # ---------- BET AMOUNT RECEIVED (text handler se aayega) ----------
    # roll_s / roll_b ab direct text se nahi, bet_amount_input ke baad dikhega

    elif data in ["roll_s", "roll_b"]:
        if uid not in user_states or "bet_amt" not in user_states[uid]:
            await query.answer("❌ Pehle amount chunein!", show_alert=True)
            return
        amt = user_states[uid]["bet_amt"]

        dice_msg = await client.send_dice(chat_id=query.message.chat.id, emoji="🎲")
        dice_value = dice_msg.dice.value
        res = "s" if dice_value <= 3 else "b"

        if data.split("_")[1] == res:
            win_amt = amt * 2  # 2x payout
            update_bal(uid, win_amt)
            msg = f"🎲 **Dice: {dice_value}**\n\n🎉 **{query.from_user.first_name} Jeet Gaya!**\n💰 ₹{win_amt} add hue."
            status_msg = "Jeeta"
            amount_final = win_amt
        else:
            update_bal(uid, -amt)
            msg = f"🎲 **Dice: {dice_value}**\n\n❌ **{query.from_user.first_name} Haar Gaya!**\n💸 ₹{amt} kate."
            status_msg = "Haara"
            amount_final = -amt

        # Update Channel
        try:
            user_mention = f"@{query.from_user.username}" if query.from_user.username else query.from_user.first_name
            await client.send_message(UPDATE_CHANNEL,
                f"🎲 **New Game Result**\n\n"
                f"👤 **Player:** {user_mention}\n"
                f"💰 **Bet:** ₹{amt}\n"
                f"🎯 **Choice:** {'Small' if data.split('_')[1] == 's' else 'Big'}\n"
                f"🎲 **Dice:** {dice_value}\n"
                f"🏆 **Result:** {status_msg}\n"
                f"💵 **Amount:** ₹{amount_final}")
        except Exception as e:
            print(f"Channel Error: {e}")

        new_bal = get_bal(uid)
        await dice_msg.reply_text(
            f"{msg}\n\n💰 **New Balance: ₹{new_bal}**",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Back", callback_data="back")]])
        )
        if uid in user_states: del user_states[uid]

    elif data == "back":
        bal = get_bal(uid)
        if is_private:
            await query.message.edit_text(
                f"🎲 **Dice Game**\n\n💰 Balance: ₹{bal}\n\nOption chunein:",
                reply_markup=InlineKeyboardMarkup(private_menu_buttons())
            )
        else:
            await query.message.edit_text(
                f"🎲 **Dice Game**\n\n💰 **{query.from_user.first_name}** ka Balance: ₹{bal}\n\n👇 Khelein:",
                reply_markup=InlineKeyboardMarkup(group_menu_buttons())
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
        await query.message.edit_text(f"💸 **Withdraw**\n\n💰 Balance: ₹{bal}\n\nKitne rupaye withdraw karne hain? (Sirf number type karein):")

    elif data.startswith("w_app_"):
        if uid != ADMIN_ID:
            await query.answer("❌ Sirf Admin!", show_alert=True); return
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
        if uid != ADMIN_ID:
            await query.answer("❌ Sirf Admin!", show_alert=True); return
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

# ---------- TEXT HANDLER (PRIVATE ONLY) ----------
@app.on_message(filters.text & filters.private & ~filters.command(["start", "admin"]))
async def handle_text(client, message):
    uid = message.from_user.id
    text = message.text.strip()
    if uid not in user_states: return
    state = user_states[uid].get("action")

    # ---------- BET AMOUNT INPUT ----------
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
            user_states[uid] = {"bet_amt": amt, "action": None}
            buttons = [
                [InlineKeyboardButton("🔴 Small (1-3)", callback_data="roll_s"), InlineKeyboardButton("🟢 Big (4-6)", callback_data="roll_b")],
                [InlineKeyboardButton("🔙 Back", callback_data="play_menu")]
            ]
            await message.reply_text(
                f"🎲 **Bet: ₹{amt}**\n\nSmall ya Big chunein:",
                reply_markup=InlineKeyboardMarkup(buttons)
            )
        except:
            await message.reply_text("❌ Galat number. Sirf number type karein (jaise: 10)")

    elif state == "support_ticket":
        user_mention = f"@{message.from_user.username}" if message.from_user.username else message.from_user.first_name
        try:
            await client.send_message(ADMIN_ID,
                f"🚨 **New Support Ticket**\n\n👤 {user_mention}\n🆔 `{uid}`\n\n📝 {text}\n\n👉 *Reply karne ke liye is message par long press karke Reply karein.*")
            await message.reply_text("✅ Admin ko bhej diya. Jaldi reply karenge!")
        except Exception as e:
            await message.reply_text(f"❌ Error: {e}")
        del user_states[uid]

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
