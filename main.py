import asyncio
import os
from pyrogram import Client, filters
from pyrogram.types import Message, InlineKeyboardMarkup, InlineKeyboardButton, CallbackQuery
from pyrogram.errors import FloodWait
from aiohttp import web
from pymongo import MongoClient

# ================= AAPKI DETAILS =================
API_ID = 30689490
API_HASH = "3c17e8fb46bc94d953edc04c42eba296"
BOT_TOKEN = "9141083018:AAEYgkAnXZE6ePn9SkykifrNhZ-SrUcLw5s"

# Yahan apni MongoDB ki link daalein
MONGO_URI = "mongodb+srv://r75912093_db_user:rmXhrAoy5jCQrTs@cluster0.yc1se2v.mongodb.net/?retryWrites=true&w=majority"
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

# Saare active userbots ko memory me rakhne ke liye
active_userbots = {}
user_states = {}

# --- Dummy Web Server (Render port fix) ---
async def web_server():
    async def handle(request):
        return web.Response(text="Bot is running!")
    app_web = web.Application()
    app_web.router.add_get('/', handle)
    runner = web.AppRunner(app_web)
    await runner.setup()
    port = int(os.environ.get("PORT", 8080))
    site = web.TCPSite(runner, '0.0.0.0', port)
    await site.start()
    print(f"✅ Web Server Chalu Hai Port {port} par.")

# --- AUTO REPLY & BROADCAST LOGIC ---
async def start_userbot(user_id, session_string):
    try:
        ub = Client(f"userbot_{user_id}", api_id=API_ID, api_hash=API_HASH, session_string=session_string, in_memory=True)
        await ub.start()
        
        # Auto Reply Handler for this user
        @ub.on_message(filters.private & filters.incoming & ~filters.me)
        async def auto_reply(client: Client, message: Message):
            # Database se reply fetch karo
            user_data = users_col.find_one({"user_id": user_id})
            reply_text = user_data.get("reply_text", "Main abhi busy hoon, thodi der me reply karunga.")
            
            try:
                await asyncio.sleep(5)
                if message.from_user:
                    await message.reply_text(reply_text)
            except FloodWait as e:
                await asyncio.sleep(e.value)
            except Exception as e:
                print(f"Reply Error: {e}")

        active_userbots[user_id] = ub
        print(f"✅ Userbot started for {user_id}")
        return True
    except Exception as e:
        print(f"❌ Failed to start userbot {user_id}: {e}")
        return False

# --- BOT COMMANDS ---
@bot.on_message(filters.command("start") & filters.private)
async def start_cmd(client: Client, message: Message):
    user_id = message.from_user.id
    
    # Check agar user pehle se logged in hai
    user_data = users_col.find_one({"user_id": user_id})
    
    if user_data and user_data.get("session_string"):
        keyboard = InlineKeyboardMarkup([
            [InlineKeyboardButton("📝 Set Auto Reply", callback_data="set_reply")],
            [InlineKeyboardButton("📢 Broadcast Message", callback_data="broadcast_info")]
        ])
        await message.reply_text("**Welcome Back!**\n\nAapka account pehle se login hai. Neeche se options chunein.", reply_markup=keyboard)
    else:
        keyboard = InlineKeyboardMarkup([
            [InlineKeyboardButton("🔑 Login with Session", callback_data="login_session")]
        ])
        await message.reply_text("**Welcome!**\n\nBot use karne ke liye apna account login karein. Aapko Pydroid 3 wali Session String daalni hogi.", reply_markup=keyboard)

@bot.on_callback_query()
async def callback_handler(client: Client, callback_query: CallbackQuery):
    user_id = callback_query.from_user.id
    data = callback_query.data
    
    if data == "login_session":
        user_states[user_id] = "waiting_session"
        await callback_query.message.edit_text("Apni **Session String** yahan paste karein:\n\n_(Jo aapne Pydroid 3 se banayi thi)_")
        
    elif data == "set_reply":
        user_states[user_id] = "waiting_reply"
        await callback_query.message.edit_text("Jo message aap Auto-Reply me bhejna chahte hain, wo type karein:")
        
    elif data == "broadcast_info":
        await callback_query.answer("Broadcast ke liye type karein: /broadcast Aapka Message", show_alert=True)

@bot.on_message(filters.private & filters.text & ~filters.command(["start", "broadcast"]))
async def input_handler(client: Client, message: Message):
    user_id = message.from_user.id
    text = message.text
    
    if user_id not in user_states:
        return
        
    state = user_states[user_id]
    
    # 1. Session String mili
    if state == "waiting_session":
        status = await message.reply_text("🔄 Account login ho raha hai...")
        
        success = await start_userbot(user_id, text)
        if success:
            users_col.update_one({"user_id": user_id}, {"$set": {"session_string": text}}, upsert=True)
            await status.edit_text("✅ Account successfully login ho gaya!")
            
            # Show menu again
            keyboard = InlineKeyboardMarkup([
                [InlineKeyboardButton("📝 Set Auto Reply", callback_data="set_reply")],
                [InlineKeyboardButton("📢 Broadcast Message", callback_data="broadcast_info")]
            ])
            await message.reply_text("Ab aap Auto-Reply set kar sakte hain ya Broadcast bhej sakte hain.", reply_markup=keyboard)
        else:
            await status.edit_text("❌ Session String galat hai ya expire ho gayi hai. Nayi string banayein.")
            
        user_states[user_id] = None
        
    # 2. Reply Text mila
    elif state == "waiting_reply":
        users_col.update_one({"user_id": user_id}, {"$set": {"reply_text": text}}, upsert=True)
        await message.reply_text(f"✅ **Auto-Reply Set!**\n\nAb koi DM karega toh yeh jayega:\n_{text}_")
        user_states[user_id] = None

# --- BROADCAST COMMAND ---
@bot.on_message(filters.command("broadcast") & filters.private)
async def broadcast_cmd(client: Client, message: Message):
    user_id = message.from_user.id
    
    if len(message.command) < 2:
        await message.reply_text("❌ Format: `/broadcast Aapka Message`")
        return
        
    if user_id not in active_userbots:
        await message.reply_text("❌ Aapka account active nahi hai. Pehle /start karke login karein.")
        return
        
    msg_text = message.text.split(None, 1)[1]
    status_msg = await message.reply_text("🔄 Broadcast shuru ho raha hai...")
    
    ub = active_userbots[user_id]
    count = 0
    failed = 0
    
    async for dialog in ub.get_dialogs():
        if dialog.chat.type == "private" and not dialog.chat.is_bot:
            try:
                await ub.send_message(dialog.chat.id, msg_text)
                count += 1
                await asyncio.sleep(3) # 3 second delay
            except FloodWait as e:
                await asyncio.sleep(e.value)
                await ub.send_message(dialog.chat.id, msg_text)
                count += 1
            except Exception:
                failed += 1
                
    await status_msg.edit_text(f"✅ **Broadcast Complete!**\n\nBheja: `{count}`\nFail: `{failed}`")

# --- STARTUP: LOAD SAVED ACCOUNTS ---
async def load_accounts():
    print("🔄 Purane accounts load ho rahe hain...")
    for user in users_col.find({"session_string": {"$exists": True}}):
        await start_userbot(user["user_id"], user["session_string"])

async def main():
    print("🚀 Master Bot Start Ho Raha Hai...")
    await web_server()
    await bot.start()
    await load_accounts() # Pehle se login accounts chalu karo
    print("✅ Bot Ready Hai!")
    await asyncio.Event().wait()

if __name__ == "__main__":
    asyncio.run(main())
