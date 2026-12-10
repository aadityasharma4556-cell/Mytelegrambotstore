import asyncio
import os
from pyrogram import Client, filters
from pyrogram.types import Message
from pyrogram.errors import FloodWait
from aiohttp import web

# ================= AAPKI DETAILS =================
API_ID = 36521853
API_HASH = "81d0dd3e94f2cc91c801aa0e33534cc0"
BOT_TOKEN = "9082699192:AAEDgbtQtYXDj5XyDSfZGTykKs8EzfkNe-o" # Apna poora token yahan daalein

# =================================================

# Main Bot (Commands ke liye)
bot = Client("main_bot", api_id=API_ID, api_hash=API_HASH, bot_token=BOT_TOKEN, in_memory=True)

user_states = {}
active_userbots = {}
saved_reply = {"text": "Main abhi busy hoon, thodi der me reply karunga."}

# --- RENDER PORT FIX (Dummy Web Server) ---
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
    print(f"✅ Web Server Port {port} par chalu ho gaya!")

# --- BOT COMMANDS ---
@bot.on_message(filters.command("start") & filters.private)
async def start_cmd(client: Client, message: Message):
    user_id = message.from_user.id
    
    if user_id in active_userbots:
        await message.reply_text(
            f"✅ **Aapka account already login hai!**\n\n"
            f"Abhi ka reply: `{saved_reply['text']}`\n\n"
            f"Naya reply set karne ke liye `/setreply Aapka Message` bhejein."
        )
        return

    user_states[user_id] = "waiting_session"
    await message.reply_text(
        "**Welcome!**\n\n"
        "Bot ko use karne ke liye apni **Session String** yahan paste karein.\n"
        "_(Jo aapne Pydroid 3 me banayi thi, `BQ...` se shuru hone wali)_"
    )

# --- INPUT HANDLER (Session String) ---
@bot.on_message(filters.private & filters.text & ~filters.command(["start", "setreply"]))
async def input_handler(client: Client, message: Message):
    user_id = message.from_user.id
    text = message.text.strip()

    if user_id in user_states and user_states[user_id] == "waiting_session":
        status = await message.reply_text("🔄 Account login ho raha hai...")
        
        try:
            ub = Client(f"user_{user_id}", api_id=API_ID, api_hash=API_HASH, session_string=text, in_memory=True)
            await ub.start()
            
            # Auto reply setup
            @ub.on_message(filters.private & filters.incoming & ~filters.me)
            async def auto_reply_handler(client: Client, message: Message):
                try:
                    await asyncio.sleep(5)
                    if message.from_user:
                        await message.reply_text(saved_reply["text"])
                except FloodWait as e:
                    await asyncio.sleep(e.value)
                except Exception as e:
                    print(f"Error: {e}")

            active_userbots[user_id] = ub
            await status.edit_text(
                "✅ **Account successfully login ho gaya!**\n\n"
                "Ab koi aapko DM karega toh auto-reply jayega.\n"
                "Reply badalne ke liye `/setreply Aapka Message` bhejein."
            )
            user_states[user_id] = None
            
        except Exception as e:
            await status.edit_text(f"❌ **Login fail ho gaya!**\n\nError: `{e}`\n\nKripya sahi Session String bhejein.")
            user_states[user_id] = None

# --- SET REPLY COMMAND ---
@bot.on_message(filters.command("setreply") & filters.private)
async def set_reply_cmd(client: Client, message: Message):
    user_id = message.from_user.id
    
    if user_id not in active_userbots:
        await message.reply_text("❌ Pehle /start karke apna account login karein.")
        return
        
    if len(message.command) < 2:
        await message.reply_text("❌ Format: `/setreply Main abhi busy hoon`")
        return
        
    new_reply = message.text.split(None, 1)[1]
    saved_reply["text"] = new_reply
    await message.reply_text(f"✅ **Reply Set Ho Gaya!**\n\nAb koi DM karega toh yeh jayega:\n_{new_reply}_")

# --- START EVERYTHING ---
async def main():
    print("🚀 Bot Start Ho Raha Hai (Render Mode)...")
    await web_server() # Web server start karo
    await bot.start()  # Bot start karo
    print("✅ Bot Ready Hai!")
    await asyncio.Event().wait() # Bot ko chalta rakho

if __name__ == "__main__":
    asyncio.run(main())
