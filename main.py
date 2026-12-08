import os
import asyncio
from pyrogram import Client, filters, idle
from pyrogram.types import InlineKeyboardMarkup, InlineKeyboardButton, Message, CallbackQuery
from pyrogram.errors import SessionPasswordNeeded
from pymongo import MongoClient

# ================= CONFIGURATION (AAPKI DETAILS) =================
API_ID = 30689490
API_HASH = "3c17e8fb46bc94d953edc04c42eba296"
BOT_TOKEN = "8920297082:AAHL3W2TO5R9BtyuNu_LZV9aCrr26hWlc5g"

# MongoDB Setup (Aapke screenshot wale details)
MONGO_URI = "mongodb+srv://r75912093_db_user:rmXhrAoy5jCQrTs@cluster0.yc1se2v.mongodb.net/?retryWrites=true&w=majority"

# =================================================================

try:
    mongo_client = MongoClient(MONGO_URI)
    db = mongo_client["auto_reply_bot"]
    users_col = db["users"]
    accounts_col = db["accounts"]
    print("✅ MongoDB Connected Successfully!")
except Exception as e:
    print(f"❌ MongoDB Connection Failed: {e}")

# Main Bot Client
app = Client("my_main_bot", api_id=API_ID, api_hash=API_HASH, bot_token=BOT_TOKEN, in_memory=True)

# Memory me data save karne ke liye
userbots = {}
user_states = {}

# --- UI Functions ---
def main_menu():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("➕ Add Account", callback_data="add_acc"), InlineKeyboardButton("📝 Set DM Reply", callback_data="set_reply")],
        [InlineKeyboardButton("🔄 Toggle Auto Reply", callback_data="toggle_reply")]
    ])

# --- Start Command ---
@app.on_message(filters.command("start") & filters.private)
async def start_cmd(client: Client, message: Message):
    await message.reply_text("**Welcome to Auto Reply Bot!**\n\n1. Apna Account add karein.\n2. Apna Reply Message set karein.\n3. Auto Reply chalu karein.", reply_markup=main_menu())

# --- Buttons Handler ---
@app.on_callback_query()
async def callback_handler(client: Client, callback_query: CallbackQuery):
    data = callback_query.data
    user_id = callback_query.from_user.id
    
    if data == "add_acc":
        user_states[user_id] = "waiting_phone"
        await callback_query.message.edit_text("Apna Phone Number bhejein (Format: +91xxxxxxxxxx):\n\n_Cancel: /start_")
        
    elif data == "set_reply":
        user_states[user_id] = "waiting_reply_text"
        await callback_query.message.edit_text("Jo message aap DM mein bhejna chahte hain, wo type karke bhejein:\n\n_Cancel: /start_")
        
    elif data == "toggle_reply":
        user_data = accounts_col.find_one({"user_id": user_id})
        if user_data and user_data.get("session_string"):
            if user_id in userbots:
                await callback_query.answer("✅ Auto Reply Pehle Se ON Hai!", show_alert=True)
            else:
                await callback_query.answer("🔄 Auto Reply Start Ho Raha Hai...", show_alert=True)
                await load_single_account(user_id, user_data["session_string"])
        else:
            await callback_query.answer("❌ Pehle Account Add Karein!", show_alert=True)

# --- Text Inputs Handler (Phone, OTP, 2FA, Reply) ---
@app.on_message(filters.private & filters.text & ~filters.command("start"))
async def input_handler(client: Client, message: Message):
    user_id = message.from_user.id
    text = message.text

    if user_id not in user_states:
        return

    state = user_states[user_id]
    
    # 1. Phone Number mila
    if state == "waiting_phone":
        await message.reply_text("Account process ho raha hai... OTP aapke Telegram par bheja ja raha hai.")
        try:
            ub = Client(f"session_{user_id}", api_id=API_ID, api_hash=API_HASH, in_memory=True)
            await ub.connect()
            sent_code = await ub.send_code(text)
            user_states[user_id] = {"state": "waiting_otp", "phone": text, "ub": ub, "hash": sent_code.phone_code_hash}
            await message.reply_text("📩 OTP aapke Telegram par aaya hai. Kripya yahan OTP bhejein:")
        except Exception as e:
            await message.reply_text(f"❌ Error: {e}")
            user_states[user_id] = None
            
    # 2. OTP mila
    elif isinstance(state, dict) and state.get("state") == "waiting_otp":
        ub = state["ub"]
        phone = state["phone"]
        phone_code_hash = state["hash"]
        
        try:
            await ub.sign_in(phone, phone_code_hash, text)
            session_string = await ub.export_session_string()
            accounts_col.update_one({"user_id": user_id}, {"$set": {"session_string": session_string}}, upsert=True)
            
            userbots[user_id] = ub
            await start_userbot_listener(ub, user_id)
            await message.reply_text("✅ Account successfully added aur Auto-Reply ON ho gaya!", reply_markup=main_menu())
            user_states[user_id] = None
            
        except SessionPasswordNeeded:
            user_states[user_id] = {"state": "waiting_2fa", "ub": ub, "phone": phone, "hash": phone_code_hash}
            await message.reply_text("🔒 Aapke account par 2-Step Verification (Password) laga hai. Kripya apna Password bhejein:")
            
        except Exception as e:
            await message.reply_text(f"❌ Login Error: {e}. Dobara /start dabayein.")
            user_states[user_id] = None
            
    # 3. 2FA Password mila
    elif isinstance(state, dict) and state.get("state") == "waiting_2fa":
        ub = state["ub"]
        try:
            await ub.check_password(text)
            session_string = await ub.export_session_string()
            accounts_col.update_one({"user_id": user_id}, {"$set": {"session_string": session_string}}, upsert=True)
            
            userbots[user_id] = ub
            await start_userbot_listener(ub, user_id)
            await message.reply_text("✅ 2FA Account successfully added aur Auto-Reply ON ho gaya!", reply_markup=main_menu())
            user_states[user_id] = None
        except Exception as e:
            await message.reply_text(f"❌ Password Error: {e}")
            user_states[user_id] = None
            
    # 4. Reply Text mila
    elif state == "waiting_reply_text":
        users_col.update_one({"user_id": user_id}, {"$set": {"reply_text": text}}, upsert=True)
        await message.reply_text("✅ DM Reply Message Set ho gaya!", reply_markup=main_menu())
        user_states[user_id] = None

# --- Userbot Listener (DM Auto Reply Logic) ---
async def start_userbot_listener(userbot: Client, owner_id: int):
    @userbot.on_message(filters.private & ~filters.me)
    async def auto_reply_handler(client: Client, message: Message):
        user_data = users_col.find_one({"user_id": owner_id})
        if user_data and user_data.get("reply_text"):
            try:
                # 5 second ka delay taaki insaan jaisa lage
                await asyncio.sleep(5)
                await message.reply_text(user_data["reply_text"])
            except Exception:
                pass

# --- Load Single Account ---
async def load_single_account(user_id, session_string):
    try:
        ub = Client(f"session_{user_id}", api_id=API_ID, api_hash=API_HASH, session_string=session_string, in_memory=True)
        await ub.start()
        userbots[user_id] = ub
        await start_userbot_listener(ub, user_id)
        print(f"✅ Loaded account for {user_id}")
    except Exception as e:
        print(f"❌ Failed to load account {user_id}: {e}")

# --- Start Saved Accounts on Bot Startup ---
async def load_saved_accounts():
    print("🔄 Loading saved accounts from MongoDB...")
    try:
        all_accounts = accounts_col.find({})
        for acc in all_accounts:
            user_id = acc["user_id"]
            session_string = acc.get("session_string")
            if session_string:
                await load_single_account(user_id, session_string)
    except Exception as e:
        print(f"Database error: {e}")

if __name__ == "__main__":
    print("🚀 Bot Start Ho Raha Hai...")
    app.start()
    asyncio.get_event_loop().run_until_complete(load_saved_accounts())
    print("✅ Bot is running perfectly! Press Ctrl+C to stop.")
    idle() # Bot ko zinda rakhne ke liye (Render ke liye zaroori hai)
    app.stop()
