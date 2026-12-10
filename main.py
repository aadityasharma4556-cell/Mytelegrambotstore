import asyncio
import os
from pyrogram import Client, filters
from pyrogram.types import Message
from pyrogram.errors import FloodWait
from aiohttp import web

# ================= AAPKI DETAILS =================
API_ID = 30689490
API_HASH = "3c17e8fb46bc94d953edc04c42eba296"
SESSION_STRING = "BQHUSNIARqyWVEXGHNwaBmNPgTCdFGL5Q-aG7TdxXukNoOiIGjCnTkTDii53LjzQn-s_N2cNpcibBF1h-k2CkI0He2t37shUWOY903NamZVcEfN4A6vodX0GtDzdRKy5bXe0UsKkQG1S39JvZNk_sGsqMTZcoSBPQnKdjrgef2K6WgYsAEwn2T2hH6mMeF1_cY7TyPgz74cjf33LjI6kwBMBWtrlyvzxzuMCKlSTYwPJey3OOgDyDrbwZP7NzwZY-RDwXgWH9CGhjiKdtapfbj56LhTlstZOy7r-FLbDyPt_-Pxs6c6f_FHj7ZcuAHWy0IuphF2l7bxZOxQZJtTaEgXQ6Hij3QAAAAHahmMDAA"
AUTO_REPLY_MESSAGE = "https://t.me/+Au2guVdwlS85NWI1"
# =================================================

app = Client("my_account", api_id=API_ID, api_hash=API_HASH, session_string=SESSION_STRING, in_memory=True)

async def web_server():
    async def handle(request):
        return web.Response(text="Bot is running successfully!")
    app_web = web.Application()
    app_web.router.add_get('/', handle)
    runner = web.AppRunner(app_web)
    await runner.setup()
    port = int(os.environ.get("PORT", 8080))
    site = web.TCPSite(runner, '0.0.0.0', port)
    await site.start()
    print(f"✅ Dummy Web Server Port {port} par chalu ho gaya!")

# YAHAN CHANGE KIYA HAI (filters.incoming add kiya hai)
@app.on_message(filters.private & filters.incoming & ~filters.me)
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

async def main():
    print("🚀 Auto-Reply Bot Start Ho Raha Hai...")
    await web_server()
    await app.start()
    print("✅ Bot aur Web Server Dono Chalu Hain!")
    await asyncio.Event().wait()

if __name__ == "__main__":
    asyncio.run(main())
