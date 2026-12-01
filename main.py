import os
import random
import qrcode
import asyncio
from io import BytesIO
from pyrogram import Client, filters
from pyrogram.types import InlineKeyboardMarkup, InlineKeyboardButton
import psycopg2
from flask import Flask
from threading import Thread

# ================= CONFIG =================
API_ID = 36521853
API_HASH = "81d0dd3e94f2cc91c801aa0e33534cc0"
# Yahan apna naya token daalein
BOT_TOKEN = "9030442014:AAEYzq9OKN_TD217KXbx5pQGx_A_l9pqwBQ"
ADMIN_ID = 8842182370
UPI_ID = "Adityasharma33@nyes"
PAYEE_NAME = "Aditya"
DATABASE_URL = os.environ.get("DATABASE_URL")

# ================= FLASK SERVER =================
web_app = Flask(__name__)

@web_app.route('/')
def home(): return "Bot is running!"

def run_web():
    port = int(os.environ.get("PORT", 8080))
    web_app.run(host='0.0.0.0', port=port)

# ================= DATABASE =================
def get_db():
    try:
        if not DATABASE_URL:
            print("ERROR: DATABASE_URL is missing!")
            return None
        return psycopg2.connect(DATABASE_URL, sslmode='require')
    except Exception as e:
        print(f"DB Connection Error: {e}")
        return None

def init_db():
    conn = get_db()
    if conn:
        try:
            cur = conn.cursor()
            cur.execute('''CREATE TABLE IF NOT EXISTS users (user_id BIGINT PRIMARY KEY, balance REAL DEFAULT 0, upi TEXT DEFAULT '')''')
            conn.commit()
            cur.close()
            conn.close()
            print("Database initialized successfully.")
        except Exception as e:
            print(f"DB Init Error: {e}")

init_db()

def get_bal(uid):
    conn = get_db()
    if not conn: return 0.0
    cur = conn.cursor()
    cur.execute("SELECT balance FROM users WHERE user_id=%s", (uid,))
    res = cur.fetchone()
    conn.close()
    return res[0] if res else 0.0

def update_bal(uid, amt):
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

# ================= BOT LOGIC =================
app = Client("dice_bot", api_id=API_ID, api_hash=API_HASH, bot_token=BOT_TOKEN, in_memory=True)

def main_menu(uid):
    bal = get_bal(uid)
    buttons = [
        [InlineKeyboardButton("🎮 Play Dice", callback_data="play")],
        [InlineKeyboardButton("💰 Deposit", callback_data="dep"), InlineKeyboardButton("💸 Withdraw", callback_data="wd")],
        [InlineKeyboardButton("👤 Profile", callback_data="prof")]
    ]
    return f"🎲 **Dice Game**\n\n💰 Balance: ₹{bal}\n\nOption chunein:", InlineKeyboardMarkup(buttons)

@app.on_message(filters.command("start"))
async def start(client, message):
    uid = message.from_user.id
    update_bal(uid, 0)
    text, markup = main_menu(uid)
    await message.reply_text(text, reply_markup=markup)

@app.on_callback_query()
async def callbacks(client, query):
    uid = query.from_user.id
    data = query.data
    bal = get_bal(uid)

    if data == "play":
        buttons = [[InlineKeyboardButton("🔴 Small (1-3)", callback_data="s"), InlineKeyboardButton("🟢 Big (4-6)", callback_data="b")], [InlineKeyboardButton("🔙 Back", callback_data="back")]]
        await query.message.edit_text("Bet ₹5 hai. Option chunein:", reply_markup=InlineKeyboardMarkup(buttons))
    
    elif data in ["s", "b"]:
        if bal < 5: 
            await query.answer("❌ Min ₹5 bet!", show_alert=True); return
        dice = random.randint(1, 6)
        res = "s" if dice <= 3 else "b"
        if data == res:
            update_bal(uid, 5)
            msg = f"🎲 Dice: {dice}\n🎉 Jeete! ₹5 add."
        else:
            update_bal(uid, -5)
            msg = f"🎲 Dice: {dice}\n❌ Hare! ₹5 kate."
        await query.message.edit_text(msg, reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Back", callback_data="back")]]))

    elif data == "back":
        text, markup = main_menu(uid)
        await query.message.edit_text(text, reply_markup=markup)

    elif data == "prof":
        await query.message.edit_text(f"👤 **Profile**\nBalance: ₹{bal}\nUPI: `{get_upi(uid)}`", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Back", callback_data="back")]]))

    elif data == "dep":
        qr = qrcode.make(f"upi://pay?pa={UPI_ID}&pn={PAYEE_NAME}&cu=INR")
        bio = BytesIO(); bio.name = 'qr.png'; qr.save(bio, 'PNG'); bio.seek(0)
        await query.message.delete()
        await client.send_photo(query.message.chat.id, photo=bio, caption=f"💰 **Deposit**\nQR scan karein ya UPI: `{UPI_ID}`\n\nUTR (12 digit) yahan bhejein.", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Back", callback_data="back")]]))

    elif data == "wd":
        if bal < 100: 
            await query.answer("❌ Min ₹100!", show_alert=True); return
        upi = get_upi(uid)
        if not upi: 
            await query.message.edit_text("⚠️ Pehle UPI set karein (chat mein type karein)."); return
        
        await client.send_message(ADMIN_ID, f"🚨 **WITHDRAW REQUEST**\nUser: `{uid}`\nAmt: ₹{bal}\nUPI: `{upi}`", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("✅ Approve", callback_data=f"wok_{uid}_{bal}"), InlineKeyboardButton("❌ Reject", callback_data=f"wno_{uid}")]]))
        await query.message.edit_text(f"✅ Request bhej di gayi. ₹{bal} approve hone par aayega.")

@app.on_message(filters.text & ~filters.command(["start"]))
async def handle_text(client, message):
    uid = message.from_user.id
    text = message.text.strip()
    
    if "@" in text and " " not in text and "." in text.split("@")[1]:
        set_upi(uid, text)
        await message.reply_text(f"✅ UPI set: `{text}`")
        return

    if text.isdigit() and len(text) == 12:
        buttons = [[InlineKeyboardButton("✅ Approve ₹100", callback_data=f"ok_{uid}"), InlineKeyboardButton("❌ Reject", callback_data=f"no_{uid}")]]
        await client.send_message(ADMIN_ID, f"💰 **DEPOSIT**\nUser: `{uid}`\nUTR: `{text}`", reply_markup=InlineKeyboardMarkup(buttons))
        await message.reply_text("⏳ Admin ko bhej diya. Wait karein.")
        return

@app.on_callback_query(filters.regex(r"^(ok|no|wok|wno)_"))
async def admin_action(client, query):
    if query.from_user.id != ADMIN_ID: return
    data = query.data.split("_")
    action = data[0]
    target = int(data[1])

    if action == "ok":
        update_bal(target, 100)
        await client.send_message(target, "✅ Deposit approve! ₹100 add hue.")
        await query.message.edit_text("✅ Approved!")
    elif action == "no":
        await client.send_message(target, "❌ Deposit reject.")
        await query.message.edit_text("❌ Rejected!")
    elif action == "wok":
        amt = float(data[2])
        update_bal(target, -amt)
        await client.send_message(target, f"✅ Withdraw approve! ₹{amt} bhej diye gaye.")
        await query.message.edit_text(f"✅ Withdraw ₹{amt} Approved!")
    elif action == "wno":
        await client.send_message(target, "❌ Withdraw reject. Balance safe hai.")
        await query.message.edit_text("❌ Withdraw Rejected!")

# ================= FINAL START (100% WORKING FIX) =================
if __name__ == "__main__":
    # Flask server chalu karein
    Thread(target=run_web, daemon=True).start()
    print("Web server started...")
    
    print("Bot Start Ho Raha Hai...")
    
    # Pyrogram V2 ke liye loop set karein
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    
    print("Telegram se connect ho raha hai...")
    
    try:
        app.run()
        print("Bot successfully connected and running!")
    except Exception as e:
        print(f"Bot crash error: {e}")
