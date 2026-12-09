import asyncio
from pyrogram import Client, filters
from pyrogram.types import Message
from pyrogram.errors import FloodWait

# ================= AAPKI DETAILS =================
API_ID = 30689490
API_HASH = "3c17e8fb46bc94d953edc04c42eba296"

# Aapki Session String (Yeh wahi hai jo aapne di thi, ise waise hi rehne dein)
SESSION_STRING = "BQHUSNIARqyWVEXGHNwaBmNPgTCdFGL5Q-aG7TdxXukNoOiIGjCnTkTDii53LjzQn-s_N2cNpcibBF1h-k2CkI0He2t37shUWOY903NamZVcEfN4A6vodX0GtDzdRKy5bXe0UsKkQG1S39JvZNk_sGsqMTZcoSBPQnKdjrgef2K6WgYsAEwn2T2hH6mMeF1_cY7TyPgz74cjf33LjI6kwBMBWtrlyvzxzuMCKlSTYwPJey3OOgDyDrbwZP7NzwZY-RDwXgWH9CGhjiKdtapfbj56LhTlstZOy7r-FLbDyPt_-Pxs6c6f_FHj7ZcuAHWy0IuphF2l7bxZOxQZJtTaEgXQ6Hij3QAAAAHahmMDAA"

# Yahan apna Reply Message likhein
AUTO_REPLY_MESSAGE = "Main abhi busy hoon, thodi der me reply karunga."
# =================================================

app = Client("my_account", api_id=API_ID, api_hash=API_HASH, session_string=SESSION_STRING, in_memory=True)

@app.on_message(filters.private & ~filters.me)
async def auto_reply_handler(client: Client, message: Message):
    try:
        # 5 second ka delay taaki insaan jaisa lage
        await asyncio.sleep(5) 
        
        # Sirf tab reply karega jab message kisi user ne bheja ho (groups/channels ignore)
        if message.from_user:
            await message.reply_text(AUTO_REPLY_MESSAGE)
            print(f"✅ Replied to {message.from_user.id}")
            
    except FloodWait as e:
        print(f"⚠️ Telegram ne {e.value} seconds ka wait bola hai.")
        await asyncio.sleep(e.value)
        
    except Exception as e:
        # Agar koi error aaye toh bot crash nahi hoga, sirf log me print karega
        print(f"❌ Error aaya par bot chalu rahega: {e}")

if __name__ == "__main__":
    print("🚀 Auto-Reply Bot Start Ho Raha Hai...")
    app.run()
