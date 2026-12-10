import asyncio
import os
from pyrogram import Client, filters
from pyrogram.types import Message
from pyrogram.errors import FloodWait
from aiohttp import web  # Render ko "website" dikhane ke liye

# ================= AAPKI DETAILS =================
API_ID = 30689490
API_HASH = "3c17e8fb46bc94d953edc04c42eba296"
SESSION_STRING = "BQHUSNIARqyWVEXGHNwaBmNPgTCdFGL5Q-aG7TdxXukNoOiIGjCnTkTDii53LjzQn-s_N2cNpcibBF1h-k2CkI0He2t37shUWOY903NamZVcEfN4A6vodX0GtDzdRKy5bXe0UsKkQG1S39JvZNk_sGsqMTZcoSBPQnKdjrgef2K6WgYsAEwn2T2hH6mMeF1_cY7TyPgz74cjf33LjI6kwBMBWtrlyvzxzuMCKlSTYwPJey3OOgDyDrbwZP7NzwZY-RDwXgWH9CGhjiKdtapfbj56LhTlstZOy7r-FLbDyPt_-Pxs6c6f_FHj7ZcuAHWy0IuphF2l7bxZOxQZJtTaEgXQ6Hij3QAAAAHahmMDAA"
AUTO_REPLY_MESSAGE = "https://t.me/+Au2guVdwlS85NWI1"
# =================================================

app = Client("my_account", api_id=API_ID, api_hash=API_HASH, session_string=SESSION_STRING, in_memory=True)

# --- Dummy Web Server (Render ke port error ko fix karne ke liye) ---
async def web_server():
    async def handle(request):
        return web.Response(text="Bot is running successfully!")
    
    app_web = web.Application()
    app_web.router.add_get('/', handle)
    runner = web.AppRunner(app_web)
    await runner.setup()
    # Render automatically PORT environment variable set karta hai
    port = int(os.environ.get("PORT", 8080))
    site = web.TCPSite(runner, '0.0.0.0', port)
    await site.start()
    print(f"✅ Dummy Web Server Port {port} par chalu ho gaya!")

# --- Auto Reply Logic ---
@app.on_message(filters.private & ~filters.me)
async def auto_reply_handler(client: Client, message: Message):
    try:
        await asyncio.sleep(5) 
        if message.from_user:
            await message.reply_text(AUTO_REPLY_MESSAGE)
            print(f"✅ Replied to {message.from_user.id}")
    except FloodWait as e:
        print(f"⚠️ Telegram ne {e.value} seconds ka wait bola hai.")
        await asyncio.sleep(e.value)
    except Exception as e:
        print(f"❌ Error aaya par bot chalu rahega: {e}")

# --- Main Run Function ---
async def main():
    print("🚀 Auto-Reply Bot Start Ho Raha Hai...")
    await web_server() # Web server start karo
    await app.start()  # Telegram bot start karo
    print("✅ Bot aur Web Server Dono Chalu Hain!")
    await asyncio.Event().wait() # Bot ko hamesha chalne ke liye rok kar rakho

if __name__ == "__main__":
    asyncio.run(main())
