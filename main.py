import asyncio
from pyrogram import Client, filters
from pyrogram.types import Message
from pyrogram.errors import FloodWait

# ================= AAPKI DETAILS =================
API_ID = 36521853
API_HASH = "81d0dd3e94f2cc91c801aa0e33534cc0"

# Yahan apna poora BOT_TOKEN daalein
BOT_TOKEN = "9250297384:AAEy7tkPJjOGXUHe6noj107YKbAgkfFt0yc" 
# =================================================

bot = Client("main_bot", api_id=API_ID, api_hash=API_HASH, bot_token=BOT_TOKEN, in_memory=True)

user_states = {}
active_userbots = {}
saved_reply = {"text": "Main abhi busy hoon, thodi der me reply karunga."}

# --- BOT COMMAND: /start ---
@bot.on_message(filters.command("start") & filters.private)
async def start_cmd(client: Client, message: Message):
    user_id = message.from_user.id
    if user_id in active_userbots:
        await message.reply_text(f"✅ **Aapka account already login hai!**\n\nReply: `{saved_reply['text']}`\nNaya reply set karne ke liye `/setreply Aapka Message` bhejein.")
        return
    user_states[user_id] = "waiting_session"
    await message.reply_text("**Welcome!**\n\nApni **Session String** yahan paste karein.")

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
            
            @ub.on_message(filters.private & filters.incoming & ~filters.me)
            async def auto_reply_handler(client: Client, message: Message):
                try:
                    await asyncio.sleep(5)
                    if message.from_user:
                        await message.reply_text(saved_reply["text"])
                except FloodWait as e:
                    await asyncio.sleep(e.value)
                except Exception:
                    pass

            active_userbots[user_id] = ub
            await status.edit_text("✅ **Account successfully login ho gaya!**\n\nAb koi DM karega toh auto-reply jayega.")
            user_states[user_id] = None
        except Exception as e:
            await status.edit_text(f"❌ **Login fail!**\nError: `{e}`")
            user_states[user_id] = None

# --- SET REPLY COMMAND ---
@bot.on_message(filters.command("setreply") & filters.private)
async def set_reply_cmd(client: Client, message: Message):
    if len(message.command) < 2:
        await message.reply_text("❌ Format: `/setreply Main busy hoon`")
        return
    new_reply = message.text.split(None, 1)[1]
    saved_reply["text"] = new_reply
    await message.reply_text(f"✅ **Reply Set!**\nAb yeh jayega:\n_{new_reply}_")

if __name__ == "__main__":
    print("🚀 Bot Start Ho Raha Hai (Pydroid Mode)...")
    bot.run()
