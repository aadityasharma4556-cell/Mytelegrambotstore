import os
import random
import qrcode
from io import BytesIO
from pyrogram import Client, filters
from pyrogram.types import InlineKeyboardMarkup, InlineKeyboardButton
import psycopg2
from flask import Flask
from threading import Thread
import asyncio

# ================= CONFIGURATION =================
API_ID = 36521853
API_HASH = "81d0dd3e94f2cc91c801aa0e33534cc0"
BOT_TOKEN = "9030442014:AAEYzq9OKN_TD217KXbx5pQGx_A_l9pqwBQ"
ADMIN_ID = 8842182370
UPI_ID = "Adityasharma33@nyes"
PAYEE_NAME = "Aditya Sharma"
DATABASE_URL = os.environ.get("DATABASE_URL")

# ================= FLASK WEB SERVER =================
web_app = Flask(__name__)

@web_app.route('/')
def home():
    return "Bot is running!"

def run_web():
    port = int(os.environ.get("PORT", 8080))
    web_app.run(host='0.0.0.0', port=port)

# ================= DATABASE SETUP =================
def get_db():
    return psycopg2.connect(DATABASE_URL, sslmode='require')

def init_db():
    try:
        conn = get_db()
        cur = conn.cursor()
        cur.execute('''CREATE TABLE IF NOT EXISTS users (user_id BIGINT PRIMARY KEY, balance REAL DEFAULT 0, upi TEXT DEFAULT '', is_admin BOOLEAN DEFAULT FALSE)''')
        cur.execute('''CREATE TABLE IF NOT EXISTS channels (channel_id BIGINT PRIMARY KEY, invite_link TEXT)''')
        conn.commit()
        cur.close()
        conn.close()
    except Exception as e:
        print(f"DB Error: {e}")

init_db()

def get_balance(user_id):
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT balance FROM users WHERE user_id=%s", (user_id,))
    res = cur.fetchone()
    conn.close()
    return res[0] if res else 0.0

def update_balance(user_id, amount):
    conn = get_db()
    cur = conn.cursor()
    cur.execute("INSERT INTO users (user_id) VALUES (%s) ON CONFLICT (user_id) DO NOTHING", (user_id,))
    cur.execute("UPDATE users SET balance = balance + %s WHERE user_id=%s", (amount, user_id))
    conn.commit()
    conn.close()

def get_upi(user_id):
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT upi FROM users WHERE user_id=%s", (user_id,))
    res = cur.fetchone()
    conn.close()
    return res[0] if res else ""

def is_admin(user_id):
    if user_id == ADMIN_ID: return True
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT is_admin FROM users WHERE user_id=%s", (user_id,))
    res = cur.fetchone()
    conn.close()
    return res[0] if res else False

def make_admin(user_id):
    conn = get_db()
    cur = conn.cursor()
    cur.execute("INSERT INTO users (user_id, is_admin) VALUES (%s, TRUE) ON CONFLICT (user_id) DO UPDATE SET is_admin = TRUE", (user_id,))
    conn.commit()
    conn.close()

# ================= BOT LOGIC =================
app = Client("dice_bot", api_id=API_ID, api_hash=API_HASH, bot_token=BOT_TOKEN)

async def check_join(client, message):
    user_id = message.from_user.id
    if is_admin(user_id): return True
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT channel_id, invite_link FROM channels")
    channels = cur.fetchall()
    conn.close()
    
    if not channels: return True
    for ch_id, link in channels:
        try:
            member = await client.get_chat_member(ch_id, user_id)
            if member.status in ["left", "kicked"]:
                buttons = [[InlineKeyboardButton("Join Channel", url=link)], [InlineKeyboardButton("✅ Verify", callback_data="verify")]]
                await message.reply_text("⚠️ Pehle channel join karein!", reply_markup=InlineKeyboardMarkup(buttons))
                return False
        except: pass
    return True

@app.on_message(filters.command("start"))
async def start(client, message):
    if not await check_join(client, message): return
    user_id = message.from_user.id
    update_balance(user_id, 0)
    
    text = f"🎲 **Dice Game Bot**\n\n💰 Balance: ₹{get_balance(user_id)}\n\nOption chunein:"
    buttons = [
        [InlineKeyboardButton("🎮 Play Dice", callback_data="play")],
        [InlineKeyboardButton("💰 Deposit", callback_data="deposit"), InlineKeyboardButton("💸 Withdraw", callback_data="withdraw")],
        [InlineKeyboardButton("👤 Profile", callback_data="profile")]
    ]
    await message.reply_text(text, reply_markup=InlineKeyboardMarkup(buttons))

@app.on_message(filters.command("admin"))
async def admin_panel(client, message):
    if not is_admin(message.from_user.id): return
    buttons = [
        [InlineKeyboardButton("📢 Add Channel", callback_data="admin_add_ch")],
        [InlineKeyboardButton("👑 Make Admin", callback_data="admin_make_admin")]
    ]
    await message.reply_text("👑 **Admin Panel**", reply_markup=InlineKeyboardMarkup(buttons))

@app.on_message(filters.command("tip"))
async def tip_command(client, message):
    try:
        args = message.text.split()
        if len(args) < 3:
            await message.reply_text("❌ `/tip amount user_id`")
            return
        amount = float(args[1])
        target_id = int(args[2])
        sender_id = message.from_user.id
        if amount < 1 or sender_id == target_id or get_balance(sender_id) < amount:
            await message.reply_text("❌ Invalid amount or insufficient balance.")
            return
        update_balance(sender_id, -amount)
        update_balance(target_id, amount)
        await message.reply_text(f"✅ Aapne `{target_id}` ko ₹{amount} tip diye!")
        try: await client.send_message(target_id, f"🎁 Aapko `{sender_id}` se ₹{amount} ka tip mila!")
        except: pass
    except: await message.reply_text("❌ Galat format.")

@app.on_callback_query()
async def callbacks(client, query):
    user_id = query.from_user.id
    data = query.data
    balance = get_balance(user_id)

    if data == "verify":
        if await check_join(client, query): await query.message.edit_text("✅ Done! Ab /start dabayein.")
        return

    if data == "admin_add_ch": await query.message.edit_text("Channel ID bhejein (-100...):"); return
    if data == "admin_make_admin": await query.message.edit_text("User ID bhejein:"); return
    
    if data == "play":
        buttons = [[InlineKeyboardButton("🔴 Small (1-3)", callback_data="small"), InlineKeyboardButton("🟢 Big (4-6)", callback_data="big")], [InlineKeyboardButton("🔙 Back", callback_data="back")]]
        await query.message.edit_text("Bet ₹5 hai:", reply_markup=InlineKeyboardMarkup(buttons))
    elif data in ["small", "big"]:
        if balance < 5: await query.answer("❌ Min ₹5 bet!", show_alert=True); return
        dice = random.randint(1, 6)
        result = "small" if dice <= 3 else "big"
        if data == result:
            update_balance(user_id, 5)
            msg = f"🎲 Dice: {dice}\n🎉 Jeete! ₹5 add."
        else:
            update_balance(user_id, -5)
            msg = f"🎲 Dice: {dice}\n❌ Hare! ₹5 kate."
        await query.message.edit_text(msg, reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Back", callback_data="back")]]))
    elif data == "back":
        text = f"🎲 **Main Menu**\n\n💰 Balance: ₹{balance}"
        buttons = [[InlineKeyboardButton("🎮 Play Dice", callback_data="play")], [InlineKeyboardButton("💰 Deposit", callback_data="deposit"), InlineKeyboardButton("💸 Withdraw", callback_data="withdraw")], [InlineKeyboardButton("👤 Profile", callback_data="profile")]]
        await query.message.edit_text(text, reply_markup=InlineKeyboardMarkup(buttons))
    elif data == "profile":
        await query.message.edit_text(f"👤 **Profile**\nBalance: ₹{balance}\nUPI: `{get_upi(user_id)}`", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Back", callback_data="back")]]))
    elif data == "deposit":
        qr = qrcode.make(f"upi://pay?pa={UPI_ID}&pn={PAYEE_NAME}&cu=INR")
        bio = BytesIO(); bio.name = 'qr.png'; qr.save(bio, 'PNG'); bio.seek(0)
        await query.message.delete()
        await client.send_photo(query.message.chat.id, photo=bio, caption=f"💰 **Deposit**\nQR scan karein ya UPI: `{UPI_ID}`\n\nUTR (12 digit) bhejein.", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Back", callback_data="back")]]))
    elif data == "withdraw":
        if balance < 100: await query.answer("❌ Min ₹100!", show_alert=True); return
        upi = get_upi(user_id)
        if not upi: await query.message.edit_text("⚠️ Pehle UPI set karein (chat mein type karein)."); return
        update_balance(user_id, -balance)
        await client.send_message(ADMIN_ID, f"🚨 **WITHDRAW**\nUser: `{user_id}`\nAmt: ₹{balance}\nUPI: `{upi}`")
        await query.message.edit_text(f"✅ Request aaya. ₹{balance} bheja jayega.")

@app.on_message(filters.text & ~filters.command(["start", "admin", "tip"]))
async def handle_text(client, message):
    user_id = message.from_user.id
    text = message.text.strip()
    
    if is_admin(user_id) and text.startswith("-100"):
        try:
            link = await client.create_chat_invite_link(int(text))
            conn = get_db(); cur = conn.cursor()
            cur.execute("INSERT INTO channels (channel_id, invite_link) VALUES (%s, %s) ON CONFLICT (channel_id) DO UPDATE SET invite_link = %s", (int(text), link.invite_link, link.invite_link))
            conn.commit(); conn.close()
            await message.reply_text("✅ Channel Added!")
        except Exception as e: await message.reply_text(f"Error: {e}")
        return
    if is_admin(user_id) and text.isdigit() and len(text) < 12:
        make_admin(int(text))
        await message.reply_text(f"✅ User `{text}` ab Admin hai!")
        return
    if "@" in text and " " not in text:
        conn = get_db(); cur = conn.cursor()
        cur.execute("INSERT INTO users (user_id) VALUES (%s) ON CONFLICT (user_id) DO NOTHING", (user_id,))
        cur.execute("UPDATE users SET upi=%s WHERE user_id=%s", (text, user_id))
        conn.commit(); conn.close()
        await message.reply_text(f"✅ UPI set: `{text}`")
        return
    if text.isdigit() and len(text) >= 10:
        buttons = [[InlineKeyboardButton("✅ Approve ₹100", callback_data=f"ok_{user_id}"), InlineKeyboardButton("❌ Reject", callback_data=f"no_{user_id}")]]
        await client.send_message(ADMIN_ID, f"💰 **DEPOSIT**\nUser: `{user_id}`\nUTR: `{text}`", reply_markup=InlineKeyboardMarkup(buttons))
        await message.reply_text("⏳ Admin ko bhej diya.")
        return

@app.on_callback_query(filters.regex(r"^(ok|no)_"))
async def admin_action(client, query):
    if not is_admin(query.from_user.id): return
    action, target_user = query.data.split("_")
    target_user = int(target_user)
    if action == "ok":
        update_balance(target_user, 100)
        await client.send_message(target_user, "✅ Deposit approve! ₹100 add hue.")
        await query.message.edit_text("✅ Approved!")
    else:
        await client.send_message(target_user, "❌ Deposit reject.")
        await query.message.edit_text("❌ Rejected!")

# ================= START APP (FIXED) =================
def start_bot():
    asyncio.set_event_loop(asyncio.new_event_loop())
    app.run()

if __name__ == "__main__":
    Thread(target=run_web).start()
    print("Bot Start Ho Raha Hai...")
    Thread(target=start_bot).start()
