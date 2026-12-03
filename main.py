import os
import random
from pyrogram import Client, filters
from pyrogram.types import InlineKeyboardMarkup, InlineKeyboardButton
import psycopg2
from flask import Flask
from threading import Thread

# ================= CONFIG (SAB KUCH BHARA HUA HAI) =================
API_ID = 36521853
API_HASH = "81d0dd3e94f2cc91c801aa0e33534cc0"

# Aapka Naya Bot Token
BOT_TOKEN = "9098871491:AAF0mdD_ZFl7XcrMTvLNA-x_vBCkXol5bYE" 

# Aapki Admin ID
ADMIN_ID = 8842182370 

# Aapka External Database URL
DATABASE_URL = "postgresql://dice_db_bfwd_user:6076A2JDlSemomGwUgZHmlS5T7eUTLw2@dpg-dc79j440916s73f1385g-a.ohio-postgres.render.com/dice_db_bfwd"

# ================= WEB SERVER (Render ke liye zaroori) =================
web_app = Flask(__name__)

@web_app.route('/')
def home(): return "Bot is Running!"

def run_web():
    port = int(os.environ.get("PORT", 8080))
    web_app.run(host='0.0.0.0', port=port)

# ================= DATABASE =================
def get_db():
    try:
        return psycopg2.connect(DATABASE_URL, sslmode='require')
    except Exception as e:
        print(f"DB Error: {e}")
        return None

def init_db():
    conn = get_db()
    if conn:
        cur = conn.cursor()
        cur.execute('''CREATE TABLE IF NOT EXISTS users (user_id BIGINT PRIMARY KEY, balance REAL DEFAULT 0)''')
        conn.commit()
        conn.close()
        print("Database initialized successfully.")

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

init_db()

# ================= BOT LOGIC =================
app = Client("my_bot", api_id=API_ID, api_hash=API_HASH, bot_token=BOT_TOKEN, in_memory=True)

# Start Command
@app.on_message(filters.command("start"))
async def start(client, message):
    uid = message.from_user.id
    update_bal(uid, 0)
    bal = get_bal(uid)
    
    buttons = [
        [InlineKeyboardButton("🎮 Play Dice (₹10)", callback_data="play")],
        [InlineKeyboardButton("💰 Add Money", callback_data="add"), InlineKeyboardButton("💸 Withdraw", callback_data="wd")]
    ]
    await message.reply_text(f"🎲 **Dice Game**\n\n💰 Balance: ₹{bal}\n\nOption chunein:", reply_markup=InlineKeyboardMarkup(buttons))

# Callback Handler
@app.on_callback_query()
async def callbacks(client, query):
    uid = query.from_user.id
    data = query.data
    bal = get_bal(uid)

    if data == "play":
        if bal < 10:
            await query.answer("❌ Min ₹10 chahiye!", show_alert=True)
            return
        buttons = [[InlineKeyboardButton("🔴 Small (1-3)", callback_data="s"), InlineKeyboardButton("🟢 Big (4-6)", callback_data="b")], [InlineKeyboardButton("🔙 Back", callback_data="back")]]
        await query.message.edit_text("Bet ₹10 hai. Option chunein:", reply_markup=InlineKeyboardMarkup(buttons))
    
    elif data in ["s", "b"]:
        if bal < 10: return
        dice = random.randint(1, 6)
        res = "s" if dice <= 3 else "b"
        
        if data == res:
            update_bal(uid, 10)
            msg = f"🎲 Dice: {dice}\n🎉 Jeete! ₹10 add."
        else:
            update_bal(uid, -10)
            msg = f"🎲 Dice: {dice}\n❌ Hare! ₹10 kate."
        
        buttons = [[InlineKeyboardButton("🔙 Back", callback_data="back")]]
        await query.message.edit_text(msg, reply_markup=InlineKeyboardMarkup(buttons))

    elif data == "back":
        bal = get_bal(uid)
        buttons = [
            [InlineKeyboardButton("🎮 Play Dice (₹10)", callback_data="play")],
            [InlineKeyboardButton("💰 Add Money", callback_data="add"), InlineKeyboardButton("💸 Withdraw", callback_data="wd")]
        ]
        await query.message.edit_text(f"🎲 **Dice Game**\n\n💰 Balance: ₹{bal}\n\nOption chunein:", reply_markup=InlineKeyboardMarkup(buttons))

    elif data == "add":
        await query.message.edit_text("💰 **Add Money**\n\nAdmin ko message karein: @PATELHERE01")

    elif data == "wd":
        if bal < 50:
            await query.answer("❌ Min ₹50 chahiye!", show_alert=True)
            return
        update_bal(uid, -bal)
        await client.send_message(ADMIN_ID, f"🚨 **WITHDRAW**\nUser: `{uid}`\nAmt: ₹{bal}")
        await query.message.edit_text(f"✅ Request aaya. ₹{bal} bheja jayega.")

# ================= START =================
if __name__ == "__main__":
    Thread(target=run_web, daemon=True).start()
    print("Bot Start Ho Raha Hai...")
    app.run()
