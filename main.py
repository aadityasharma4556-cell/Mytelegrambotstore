import os
import asyncio
from pyrogram import Client, filters, idle
from pyrogram.types import Message, InlineKeyboardMarkup, InlineKeyboardButton, CallbackQuery
from pymongo import MongoClient

# ================= AAPKI DETAILS =================
API_ID = 30689490
API_HASH = "3c17e8fb46bc94d953edc04c42eba296"
BOT_TOKEN = "8920297082:AAHL3W2TO5R9BtyuNu_LZV9aCrr26hWlc5g"
MONGO_URI = "mongodb+srv://r75912093_db_user:rmXhrAoy5jCQrTs@cluster0.yc1se2v.mongodb.net/?retryWrites=true&w=majority"

# YAHAN APNI SESSION STRING DAALEIN (Jo Pydroid se mili thi)
SESSION_STRING = "Yahan_Apni_Poori_Session_String_Paste_Karein"
# =================================================

# MongoDB Setup
try:
    mongo_client = MongoClient(MONGO_URI)
    db = mongo_client["auto_reply_bot"]
    users_col = db["users"]
    print("✅ MongoDB Connected!")
except Exception as e:
    print(f"❌ MongoDB Error: {e}")

# Main Bot Client
bot = Client("main_bot", api_id=API_ID, api_hash=API_HASH, bot_token=BOT_TOKEN, in_memory=True)

# Userbot Client (Aapka Account)
userbot = Client("userbot", api_id=API_ID, api_hash=API_HASH, session_string=SESSION_STRING, in_memory=True)

# --- Userbot Auto Reply Logic ---
@userbot.on_message(filters.private & ~filters.me)
async def auto_reply_handler(client: Client, message: Message):
    # Database se reply text laao
    user_data = users_col.find_one({"admin_id": "admin"})
    if user_data and user_data.get("reply_text"):
        try:
            await asyncio.sleep(5) # 5 second delay (insaan jaisa)
            await message.reply_text(user_data["reply_text"])
        except Exception as e:
            print(f"Reply Error: {e}")

# --- Bot Commands ---
@bot.on_message(filters.command("start") & filters.private)
async def start_cmd(client: Client, message: Message):
    keyboard = InlineKeyboardMarkup([
        [InlineKeyboardButton("📝 Set DM Reply", callback_data="set_reply")]
    ])
    await message.reply_text("**Welcome to Auto Reply Bot!**\n\nAapka account pehle se login hai. Neeche button se apna reply set karein.", reply_markup=keyboard)

@bot.on_callback_query()
async def callback_handler(client: Client, callback_query: CallbackQuery):
    if callback_query.data == "set_reply":
        await callback_query.message.edit_text("Jo message aap DM me bhejna chahte hain, wo type karke bhejein:")
        # State save karne ki zaroorat nahi, direct next message catch karenge
        bot.set_parse_mode(None) 

@bot.on_message(filters.private & filters.text & ~filters.command("start"))
async def input_handler(client: Client, message: Message):
    # Agar message kisi button ke baad aaya hai
    text = message.text
    users_col.update_one({"admin_id": "admin"}, {"$set": {"reply_text": text}}, upsert=True)
    await message.reply_text(f"✅ **Reply Set Ho Gaya!**\n\nAb jab bhi koi aapko DM karega, use yeh message jayega:\n_{text}_")

# --- Start Both Clients ---
async def main():
    print("🚀 Starting Bot...")
    await bot.start()
    print("🚀 Starting Userbot...")
    await userbot.start()
    print("✅ Dono Client Chalu Ho Gaye! Render par sab theek hai.")
    await idle()
    await bot.stop()
    await userbot.stop()

if __name__ == "__main__":
    asyncio.run(main())
