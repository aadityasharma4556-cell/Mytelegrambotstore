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

def get_upi(uid):
    conn = get_db()
    if not conn: return ""
    cur = conn.cursor()
    cur.execute("SELECT upi FROM users WHERE user_id=%s", (uid,))
    res = cur.fetchone()
    conn.close()
    return res[0] if res else ""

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

@app.on_message(filters.command("start"))
async def start(client, message):
    uid = message.from_user.id
    update_bal(uid, 0)
    bal = get_bal(uid)
    
    buttons = [
        [InlineKeyboardButton("🎮 Play Dice", callback_data="play_menu")],
        [InlineKeyboardButton("💰 Deposit", callback_data="deposit"), InlineKeyboardButton("💸 Withdraw", callback_data="withdraw")]
    ]
    await message.reply_text(f"🎲 **Dice Game**\n\n💰 Balance: ₹{bal}\n\nOption chunein:", reply_markup=InlineKeyboardMarkup(buttons))

# --- NAYA TIP COMMAND ---
@app.on_message(filters.command("tip"))
async def tip_command(client, message):
    uid = message.from_user.id
    try:
        args = message.text.split()
        if len(args) < 2:
            await message.reply_text("❌ Format: `/tip <amount>`\nJaise: `/tip 5`")
            return
            
        amt = float(args[1])
        if amt < 1 or amt > 100:
            await message.reply_text("❌ Tip ₹1 se ₹100 ke beech hona chahiye.")
            return

        # Tip add karo
        update_bal(uid, amt)
        await message.reply_text(f"🎁 **Tip Received!**\n\nAapko ₹{amt} ka tip mila hai. Balance mein add ho gaya!")
        
    except Exception as e:
        await message.reply_text(f"❌ Error: {str(e)}")

# Admin Command
@app.on_message(filters.command("admin") & filters.user(ADMIN_ID))
async def admin_command(client, message):
    try:
        args = message.text.split()
        target_uid = int(args[1])
        amt = float(args[2])
        
        update_bal(target_uid, amt)
        await message.reply_text(f"✅ User `{target_uid}` ka balance ₹{amt} se update kar diya gaya.")
        await client.send_message(target_uid, f"💰 Aapke balance mein ₹{amt} add kiye gaye hain.")
    except:
        await message.reply_text("❌ Format: `/admin <user_id> <amount>`")

@app.on_callback_query()
async def callbacks(client, query):
    uid = query.from_user.id
    data = query.data
    bal = get_bal(uid)

    if data == "play_menu":
        buttons = [
            [InlineKeyboardButton("₹5", callback_data="bet_5"), InlineKeyboardButton("₹10", callback_data="bet_10")],
            [InlineKeyboardButton("₹20", callback_data="bet_20"), InlineKeyboardButton("₹50", callback_data="bet_50")],
            [InlineKeyboardButton("🔙 Back", callback_data="back")]
        ]
        await query.message.edit_text("🎮 **Dice Game**\n\nKitne rupaye ka bet lagana hai?", reply_markup=InlineKeyboardMarkup(buttons))
    
    elif data.startswith("bet_"):
        amt = int(data.split("_")[1])
        if bal < amt:
            await query.answer(f"❌ Aapke paas ₹{amt} nahi hain!", show_alert=True)
            return
        
        user_states[uid] = {"bet_amt": amt}
        buttons = [[InlineKeyboardButton("🔴 Small (1-3)", callback_data="roll_s"), InlineKeyboardButton("🟢 Big (4-6)", callback_data="roll_b")], [InlineKeyboardButton("🔙 Back", callback_data="play_menu")]]
        await query.message.edit_text(f"🎲 **Bet: ₹{amt}**\n\nSmall ya Big chunein:", reply_markup=InlineKeyboardMarkup(buttons))

    elif data in ["roll_s", "roll_b"]:
        if uid not in user_states:
            await query.answer("❌ Pehle amount chunein!", show_alert=True)
            return
        
        amt = user_states[uid]["bet_amt"]
        if bal < amt:
            await query.answer("❌ Balance kam hai!", show_alert=True)
            return

        dice = random.randint(1, 6)
        res = "s" if dice <= 3 else "b"
        
        if data.split("_")[1] == res:
            if amt < 10:
                win_amt = amt - 1
            else:
                win_amt = int(amt * 1.8)
            
            update_bal(uid, win_amt)
            msg = f"🎲 **Dice: {dice}**\n\n🎉 **Aap Jeet Gaye!**\n💰 ₹{win_amt} add hue."
        else:
            update_bal(uid, -amt)
            msg = f"🎲 **Dice: {dice}**\n\n❌ **Aap Haar Gaye!**\n💸 ₹{amt} kate."
        
        buttons = [[InlineKeyboardButton("🔙 Back", callback_data="back")]]
        await query.message.edit_text(msg, reply_markup=InlineKeyboardMarkup(buttons))
        del user_states[uid]

    elif data == "back":
        bal = get_bal(uid)
        buttons = [
            [InlineKeyboardButton("🎮 Play Dice", callback_data="play_menu")],
            [InlineKeyboardButton("💰 Deposit", callback_data="deposit"), InlineKeyboardButton("💸 Withdraw", callback_data="withdraw")]
        ]
        await query.message.edit_text(f"🎲 **Dice Game**\n\n💰 Balance: ₹{bal}\n\nOption chunein:", reply_markup=InlineKeyboardMarkup(buttons))

    elif data == "deposit":
        user_states[uid] = {"action": "deposit_amount"}
        await query.message.edit_text("💰 **Deposit**\n\nKitne rupaye add karne hain? (Sirf number type karein, jaise: 100)")

    elif data == "withdraw":
        if bal < 5:
            await query.answer("❌ Min ₹5 chahiye!", show_alert=True)
            return
        user_states[uid] = {"action": "withdraw_amount"}
        await query.message.edit_text("💸 **Withdraw**\n\nKitne rupaye withdraw karne hain? (Sirf number type karein, jaise: 50)")

    elif data.startswith("approve_") or data.startswith("reject_"):
        action, t_uid, amt = data.split("_")
        t_uid = int(t_uid)
        amt = float(amt)
        
        if action == "approve":
            update_bal(t_uid, amt)
            await query.message.edit_text(f"✅ Approved! User `{t_uid}` ka balance ₹{amt} se badha.")
            await client.send_message(t_uid, f"✅ Aapki request approve ho gayi! ₹{amt} add hue.")
        else:
            await query.message.edit_text(f"❌ Rejected! User `{t_uid}` ki request reject kar di gayi.")
            await client.send_message(t_uid, f"❌ Aapki request reject kar di gayi.")

@app.on_message(filters.text & filters.private)
async def handle_text(client, message):
    uid = message.from_user.id
    text = message.text.strip()

    if uid not in user_states:
        return

    state = user_states[uid].get("action")

    if state == "deposit_amount":
        try:
            amt = float(text)
            if amt < 10:
                await message.reply_text("❌ Minimum ₹10 add kar sakte hain.")
                return
            user_states[uid] = {"action": "deposit_utr", "amount": amt}
            
            qr_data = f"upi://pay?pa={ADMIN_UPI}&pn={PAYEE_NAME}&cu=INR&am={amt}"
            qr = qrcode.make(qr_data)
            bio = BytesIO(); bio.name = 'qr.png'; qr.save(bio, 'PNG'); bio.seek(0)
            
            await client.send_photo(message.chat.id, photo=bio, caption=f"💰 **Deposit ₹{amt}**\n\nQR scan karein aur payment karein.\nPayment ke baad **12-digit UTR** number yahan type karein.")
        except:
            await message.reply_text("❌ Galat number. Sirf amount type karein (jaise: 100).")

    elif state == "deposit_utr":
        amt = user_states[uid]["amount"]
        if text.isdigit() and len(text) >= 10:
            admin_buttons = InlineKeyboardMarkup([
                [InlineKeyboardButton("✅ Approve", callback_data=f"approve_{uid}_{amt}"),
                 InlineKeyboardButton("❌ Reject", callback_data=f"reject_{uid}_{amt}")]
            ])
            await client.send_message(ADMIN_ID, f"🚨 **DEPOSIT REQUEST**\nUser: `{uid}`\nAmt: ₹{amt}\nUTR: `{text}`", reply_markup=admin_buttons)
            await message.reply_text("⏳ Admin ko request bhej di gayi. Wait karein.")
            del user_states[uid]
        else:
            await message.reply_text("❌ Galat UTR. 12-digit UTR type karein.")

    elif state == "withdraw_amount":
        try:
            amt = float(text)
            bal = get_bal(uid)
            if amt < 5:
                await message.reply_text("❌ Minimum ₹5 withdraw kar sakte hain.")
                return
            if amt > bal:
                await message.reply_text("❌ Aapke paas itna balance nahi hai.")
                return
            
            user_states[uid] = {"action": "withdraw_upi", "amount": amt}
            await message.reply_text(f"💸 **Withdraw ₹{amt}**\n\nApni UPI ID type karein (jaise: yourname@paytm)")
        except:
            await message.reply_text("❌ Galat number. Sirf amount type karein (jaise: 50).")

    elif state == "withdraw_upi":
        amt = user_states[uid]["amount"]
        if "@" in text and " " not in text:
            set_upi(uid, text)
            admin_buttons = InlineKeyboardMarkup([
                [InlineKeyboardButton("✅ Approve", callback_data=f"approve_{uid}_-{amt}"),
                 InlineKeyboardButton("❌ Reject", callback_data=f"reject_{uid}_{amt}")]
            ])
            await client.send_message(ADMIN_ID, f"🚨 **WITHDRAW REQUEST**\nUser: `{uid}`\nAmt: ₹{amt}\nUPI: `{text}`", reply_markup=admin_buttons)
            await message.reply_text(f"✅ Request bhej di gayi. ₹{amt} approve hone par aayega.")
            del user_states[uid]
        else:
            await message.reply_text("❌ Galat UPI ID. Sahi format mein type karein.")

# ================= START =================
if __name__ == "__main__":
    Thread(target=run_web, daemon=True).start()
    print("Bot Start Ho Raha Hai...")
    app.run()
