import asyncio
from pyrogram import Client, filters
from pyrogram.types import Message

# ================= AAPKI DETAILS =================
API_ID = 30689490
API_HASH = "3c17e8fb46bc94d953edc04c42eba296"

# Yahan apni Pydroid wali SESSION_STRING paste karein
SESSION_STRING = "BQHUSNIARqyWVEXGHNwaBmNPgTCdFGL5Q-aG7TdxXukNoOiIGjCnTkTDii53LjzQn-s_N2cNpcibBF1h-k2CkI0He2t37shUWOY903NamZVcEfN4A6vodX0GtDzdRKy5bXe0UsKkQG1S39JvZNk_sGsqMTZcoSBPQnKdjrgef2K6WgYsAEwn2T2hH6mMeF1_cY7TyPgz74cjf33LjI6kwBMBWtrlyvzxzuMCKlSTYwPJey3OOgDyDrbwZP7NzwZY-RDwXgWH9CGhjiKdtapfbj56LhTlstZOy7r-FLbDyPt_-Pxs6c6f_FHj7ZcuAHWy0IuphF2l7bxZOxQZJtTaEgXQ6Hij3QAAAAHahmMDAA"

# Yahan apna Reply Message likhein
AUTO_REPLY_MESSAGE = "https://t.me/+Au2guVdwlS85NWI1"
# =================================================

app = Client("my_account", api_id=API_ID, api_hash=API_HASH, session_string=SESSION_STRING, in_memory=True)

@app.on_message(filters.private & ~filters.me)
async def auto_reply_handler(client: Client, message: Message):
    try:
        await asyncio.sleep(5) # 5 second delay
        await message.reply_text(AUTO_REPLY_MESSAGE)
        print(f"Replied to {message.from_user.id}")
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    print("🚀 Auto-Reply Bot Start Ho Raha Hai...")
    app.run()
