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
BOT_TOKEN = "9098871491:AAF0mdD_ZFl7XcrMTvLNA-x_vBCkXol5bYE" # Yahan naya token daalein
ADMIN_ID = 8842182370 

# Aapki UPI ID yahan daalein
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
    if uid == ADMIN_ID: return 9999999.0 # Admin unlimited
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

@app.on_message(filters.command("start"))
async def start(client, message):
    uid = message.from_user.id
    update_bal(uid, 0)
    bal = get_bal(uid)
    
    buttons = [
        [InlineKeyboardButton("🎮 Play Dice (₹5)", callback_data="play")],
        [InlineKeyboardButton("💰 Add Money", callback_data="add"), InlineKeyboardButton("💸 Withdraw", callback_data="wd")]
    ]
    await message.reply_text(f"🎲 **Dice Game**\n\n💰 Balance: ₹{bal}\n\nOption chunein:", reply_markup=InlineKeyboardMarkup(buttons))

@app.on_message(filters.command("tip") & filters.user(ADMIN_ID))
async def tip_command(client, message):
    if not message.reply_to_message:
        await message.reply_text("⚠️ Kisi ka message reply karein aur `/tip 20` likhein.")
        return
    target_uid = message.reply_to_message.from_user.id
    try:
        args = message.text.split()
        amt = float(args[1].lower().replace("rs", "").strip())
        update_bal(target_uid, amt)
        await message.reply_text(f"✅ **₹{amt}** add ho gaye user `{target_uid}` ke balance mein.")
    except:
        await message.reply_text("❌ Format galat hai. `/tip 20` try karein.")

@app.on_callback_query()
async def callbacks(client, query):
    uid = query.from_user.id
    data = query.data
    bal = get_bal(uid)

    if data == "play":
        if bal < 5:
            await query.answer("❌ Min ₹5 chahiye!", show_alert=True)
            return
        buttons = [[InlineKeyboardButton("🔴 Small (1-3)", callback_data="s"), InlineKeyboardButton("🟢 Big (4-6)", callback_data="b")], [InlineKeyboardButton("🔙 Back", callback_data="back")]]
        await query.message.edit_text("Bet ₹5 hai. Option chunein:", reply_markup=InlineKeyboardMarkup(buttons))
    
    elif data in ["s", "b"]:
        if bal < 5: return
        dice = random.randint(1, 6)
        res = "s" if dice <= 3 else "b"
        if data == res:
            update_bal(uid, 5)
            msg = f"🎲 Dice: {dice}\n🎉 Jeete! ₹5 add."
        else:
            update_bal(uid, -5)
            msg = f"🎲 Dice: {dice}\n❌ Hare! ₹5 kate."
        buttons = [[InlineKeyboardButton("🔙 Back", callback_data="back")]]
        await query.message.edit_text(msg, reply_markup=InlineKeyboardMarkup(buttons))

    elif data == "back":
        bal = get_bal(uid)
        buttons = [
            [InlineKeyboardButton("🎮 Play Dice (₹5)", callback_data="play")],
            [InlineKeyboardButton("💰 Add Money", callback_data="add"), InlineKeyboardButton("💸 Withdraw", callback_data="wd")]
        ]
        await query.message.edit_text(f"🎲 **Dice Game**\n\n💰 Balance: ₹{bal}\n\nOption chunein:", reply_markup=InlineKeyboardMarkup(buttons))

    elif data == "add":
        # Yahan aapka QR Code generate hoga
        qr_data = f"upi://pay?pa={ADMIN_UPI}&pn={PAYEE_NAME}&cu=INR"
        qr = qrcode.make(qr_data)
        bio = BytesIO()
        bio.name = 'qr.png'
        qr.save(bio, 'PNG')
        bio.seek(0)
        
        await query.message.delete()
        await client.send_photo(
            query.message.chat.id, 
            photo=bio, 
            caption=f"💰 **Add Money**\n\nNiche diye gaye QR ko scan karein aur payment karein.\n\nPayment ke baad apna UTR number yahan type karein.",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Back", callback_data="back")]])
        )

    elif data == "wd":
        if bal < 5:
            await query.answer("❌ Min ₹5 chahiye!", show_alert=True)
            return
        await query.message.edit_text("💸 **Withdraw**\n\nApni UPI ID type karein (jaise: yourname@paytm)")

# Withdraw UPI receive karne ke liye
@app.on_message(filters.text & filters.private)
async def handle_upi(client, message):
    uid = message.from_user.id
    text = message.text.strip()
    
    # Agar UPI ID hai
    if "@" in text and " " not in text:
        set_upi(uid, text)
        bal = get_bal(uid)
        
        if bal < 5:
            await message.reply_text("❌ Min ₹5 balance chahiye.")
            return
        
        # Admin ko message aur QR bhejna
        qr_data = f"upi://pay?pa={text}&pn=User&cu=INR"
        qr = qrcode.make(qr_data)
        bio = BytesIO()
        bio.name = 'qr.png'
        qr.save(bio, 'PNG')
        bio.seek(0)
        
        await client.send_photo(ADMIN_ID, photo=bio, caption=f"🚨 **WITHDRAW REQUEST**\nUser: `{uid}`\nAmt: ₹{bal}\nUPI: `{text}`\n\nIs UPI par payment karein.")
        await message.reply_text(f"✅ Request bhej di gayi. ₹{bal} approve hone par aayega.")

# ================= START =================
if __name__ == "__main__":
    Thread(target=run_web, daemon=True).start()
    print("Bot Start Ho Raha Hai...")
    app.run()
