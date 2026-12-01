import random
import json
import os
import qrcode
from io import BytesIO
from pyrogram import Client, filters
from pyrogram.types import InlineKeyboardMarkup, InlineKeyboardButton

# ================= CONFIG =================
API_ID = 36521853
API_HASH = "81d0dd3e94f2cc91c801aa0e33534cc0"
BOT_TOKEN = "9030442014:AAEYzq9OKN_TD217KXbx5pQGx_A_l9pqwBQ"
ADMIN_ID = 8842182370
UPI_ID = "Adityasharma33@nyes"
PAYEE_NAME = "Aditya"

app = Client("dice_bot_pydroid", api_id=API_ID, api_hash=API_HASH, bot_token=BOT_TOKEN)

# ================= LOCAL DATABASE (JSON) =================
DB_FILE = "users_data.json"

def load_db():
    if os.path.exists(DB_FILE):
        with open(DB_FILE, "r") as f: return json.load(f)
    return {}

def save_db(data):
    with open(DB_FILE, "w") as f: json.dump(data, f)

def get_bal(uid):
    db = load_db()
    return db.get(str(uid), {}).get("balance", 0.0)

def update_bal(uid, amt):
    db = load_db()
    uid_str = str(uid)
    if uid_str not in db: db[uid_str] = {"balance": 0.0, "upi": ""}
    db[uid_str]["balance"] += amt
    save_db(db)

def get_upi(uid):
    db = load_db()
    return db.get(str(uid), {}).get("upi", "")

# ================= BOT =================
@app.on_message(filters.command("start"))
async def start(client, message):
    uid = message.from_user.id
    update_bal(uid, 0) # Create user if not exists
    
    buttons = [
        [InlineKeyboardButton("🎮 Play Dice", callback_data="play")],
        [InlineKeyboardButton("💰 Deposit", callback_data="dep"), InlineKeyboardButton("💸 Withdraw", callback_data="wd")],
        [InlineKeyboardButton("👤 Profile", callback_data="prof")]
    ]
    await message.reply_text(f"🎲 **Dice Game**\n\n💰 Balance: ₹{get_bal(uid)}\n\nOption chunein:", reply_markup=InlineKeyboardMarkup(buttons))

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
        buttons = [
            [InlineKeyboardButton("🎮 Play Dice", callback_data="play")],
            [InlineKeyboardButton("💰 Deposit", callback_data="dep"), InlineKeyboardButton("💸 Withdraw", callback_data="wd")],
            [InlineKeyboardButton("👤 Profile", callback_data="prof")]
        ]
        await query.message.edit_text(f"🎲 **Dice Game**\n\n💰 Balance: ₹{bal}\n\nOption chunein:", reply_markup=InlineKeyboardMarkup(buttons))

    elif data == "prof":
        await query.message.edit_text(f"👤 **Profile**\nBalance: ₹{bal}\nUPI: `{get_upi(uid)}`", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Back", callback_data="back")]]))

    elif data == "dep":
        qr = qrcode.make(f"upi://pay?pa={UPI_ID}&pn={PAYEE_NAME}&cu=INR")
        bio = BytesIO(); bio.name = 'qr.png'; qr.save(bio, 'PNG'); bio.seek(0)
        await query.message.delete()
        await client.send_photo(query.message.chat.id, photo=bio, caption=f"💰 **Deposit**\nQR scan karein ya UPI: `{UPI_ID}`\n\nUTR (12 digit) yahan bhejein.", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Back", callback_data="back")]]))

    elif data == "wd":
        if bal < 100: await query.answer("❌ Min ₹100!", show_alert=True); return
        upi = get_upi(uid)
        if not upi: await query.message.edit_text("⚠️ Pehle UPI set karein (chat mein type karein)."); return
        update_bal(uid, -bal)
        await client.send_message(ADMIN_ID, f"🚨 **WITHDRAW**\nUser: `{uid}`\nAmt: ₹{bal}\nUPI: `{upi}`")
        await query.message.edit_text(f"✅ Request aaya. ₹{bal} bheja jayega.")

@app.on_message(filters.text & ~filters.command(["start"]))
async def handle_text(client, message):
    uid = message.from_user.id
    text = message.text.strip()
    
    # UPI Set
    if "@" in text and " " not in text:
        update_bal(uid, 0) # Ensure user exists
        db = load_db()
        db[str(uid)]["upi"] = text
        save_db(db)
        await message.reply_text(f"✅ UPI set: `{text}`")
        return

    # Deposit UTR
    if text.isdigit() and len(text) >= 10:
        buttons = [[InlineKeyboardButton("✅ Approve ₹100", callback_data=f"ok_{uid}"), InlineKeyboardButton("❌ Reject", callback_data=f"no_{uid}")]]
        await client.send_message(ADMIN_ID, f"💰 **DEPOSIT**\nUser: `{uid}`\nUTR: `{text}`", reply_markup=InlineKeyboardMarkup(buttons))
        await message.reply_text("⏳ Admin ko bhej diya. Wait karein.")
        return

@app.on_callback_query(filters.regex(r"^(ok|no)_"))
async def admin_action(client, query):
    if query.from_user.id != ADMIN_ID: return
    action, target = query.data.split("_")
    target = int(target)
    if action == "ok":
        update_bal(target, 100)
        await client.send_message(target, "✅ Deposit approve! ₹100 add hue.")
        await query.message.edit_text("✅ Approved!")
    else:
        await client.send_message(target, "❌ Deposit reject.")
        await query.message.edit_text("❌ Rejected!")

# ================= RUN =================
print("Bot Start Ho Raha Hai...")
app.run()
