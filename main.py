import os
import random
import qrcode
from io import BytesIO
from pyrogram import Client, filters
from pyrogram.types import InlineKeyboardMarkup, InlineKeyboardButton
import psycopg2
from flask import Flask
from threading import Thread

# ================= CONFIG =================
API_ID = 36521853
API_HASH = "81d0dd3e94f2cc91c801aa0e33534cc0"
BOT_TOKEN = "9098871491:AAF0mdD_ZFl7XcrMTvLNA-x_vBCkXol5bYE"
ADMIN_ID = 8842182370 
ADMIN_UPI = "Aadityasharma@nyes" 
PAYEE_NAME = "Aaditya"
DATABASE_URL = "postgresql://dice_db_bfwd_user:6076A2JDlSemomGwUgZHmlS5T7eUTLw2@dpg-dc79j440916s73f1385g-a.ohio-postgres.render.com/dice_db_bfwd"

# ================= WEB SERVER =================
web_app = Flask(__name__)
@web_app.route('/')
def home(): return "Bot is Running!"
def run_web():
    port = int(os.environ.get("PORT", 8080))
    web_app.run(host='0.0.0.0', port=port)

# ================= DATABASE =================
def get_db():
    try:
        if not DATABASE_URL: return None
        return psycopg2.connect(DATABASE_URL, sslmode='require')
    except Exception as e:
        print(f"DB Error: {e}")
        return None

def init_db():
    conn = get_db()
    if conn:
        cur = conn.cursor()
        cur.execute('''CREATE TABLE IF NOT EXISTS users (user_id BIGINT PRIMARY KEY, balance REAL DEFAULT 0, upi TEXT DEFAULT '')''')
        cur.execute('''CREATE TABLE IF NOT EXISTS withdraws (id SERIAL PRIMARY KEY, user_id BIGINT, amount REAL, status TEXT DEFAULT 'Pending')''')
        # Table me channel_link aur channel_id dono add kar diye
        cur.execute('''CREATE TABLE IF NOT EXISTS channels (id SERIAL PRIMARY KEY, channel_link TEXT, channel_id TEXT UNIQUE)''')
        conn.commit()
        conn.close()
        print("Database initialized successfully.")

def get_bal(uid):
    if uid == ADMIN_ID: return 9999999.0
    conn = get_db()
    if not conn: return 0.0
    cur = conn.cursor()
    cur.execute("SELECT balance FROM users WHERE user_id=%s", (uid,))
    res = cur.fetchone()
    conn.close()
    return res[0] if res else 0.0

def update_bal(uid, amt):
    if uid == ADMIN_ID: return
    conn = get_db()
    if not conn: return
    cur = conn.cursor()
    cur.execute("INSERT INTO users (user_id) VALUES (%s) ON CONFLICT (user_id) DO NOTHING", (uid,))
    cur.execute("UPDATE users SET balance = balance + %s WHERE user_id=%s", (amt, uid))
    conn.commit()
    conn.close()

def get_upi(uid):
    conn = get_db()
    if not conn: return ""
    cur = conn.cursor()
    cur.execute("SELECT upi FROM users WHERE user_id=%s", (uid,))
    res = cur.fetchone()
    conn.close()
    return res[0] if res else ""

def set_upi(uid, upi):
    conn = get_db()
    if not conn: return
    cur = conn.cursor()
    cur.execute("INSERT INTO users (user_id) VALUES (%s) ON CONFLICT (user_id) DO NOTHING", (uid,))
    cur.execute("UPDATE users SET upi=%s WHERE user_id=%s", (upi, uid))
    conn.commit()
    conn.close()

init_db()

# ================= BOT LOGIC =================
app = Client("my_bot", api_id=API_ID, api_hash=API_HASH, bot_token=BOT_TOKEN, in_memory=True)
user_states = {}

async def check_join(client, uid):
    conn = get_db()
    if not conn: return True
    cur = conn.cursor()
    cur.execute("SELECT channel_id FROM channels")
    channels = cur.fetchall()
    conn.close()

    if not channels: return True

    # Sabko join karna padega (Admin bhi)
    for ch in channels:
        try:
            member = await client.get_chat_member(int(ch[0]), uid)
            if member.status not in ["member", "administrator", "creator"]:
                return False
        except:
            # Agar bot admin nahi hai ya ID galat hai, toh error dega. Par user ko rokna nahi hai
            continue
    return True

@app.on_message(filters.command("start"))
async def start(client, message):
    uid = message.from_user.id
    update_bal(uid, 0)
    
    # 3. Left hone par bolega Join karein, warna Verify
    if not await check_join(client, uid):
        conn = get_db()
        cur = conn.cursor()
        cur.execute("SELECT channel_link FROM channels")
        chs = cur.fetchall()
        conn.close()
        
        buttons = []
        for ch in chs:
            if ch[0]:
                buttons.append([InlineKeyboardButton("📢 Join Channel", url=ch[0])])
        buttons.append([InlineKeyboardButton("✅ Verify / Try Again", callback_data="verify_join")])
        
        await message.reply_text("⚠️ **Bot use karne ke liye pehle Channel join karein!**", reply_markup=InlineKeyboardMarkup(buttons))
        return

    bal = get_bal(uid)
    buttons = [
        [InlineKeyboardButton("🎮 Play Dice", callback_data="play_menu")],
        [InlineKeyboardButton("💰 Deposit", callback_data="deposit"), InlineKeyboardButton("💸 Withdraw", callback_data="withdraw")],
        [InlineKeyboardButton("📜 Withdraw History", callback_data="history")]
    ]
    await message.reply_text(f"🎲 **Dice Game**\n\n💰 Balance: ₹{bal}\n\nOption chunein:", reply_markup=InlineKeyboardMarkup(buttons))

@app.on_callback_query(filters.regex("^verify_join$"))
async def verify_join_callback(client, query):
    uid = query.from_user.id
    if await check_join(client, uid):
        await query.message.delete()
        bal = get_bal(uid)
        buttons = [
            [InlineKeyboardButton("🎮 Play Dice", callback_data="play_menu")],
            [InlineKeyboardButton("💰 Deposit", callback_data="deposit"), InlineKeyboardButton("💸 Withdraw", callback_data="withdraw")],
            [InlineKeyboardButton("📜 Withdraw History", callback_data="history")]
        ]
        await query.message.reply_text(f"✅ **Verified!**\n\n🎲 **Dice Game**\n\n💰 Balance: ₹{bal}\n\nOption chunein:", reply_markup=InlineKeyboardMarkup(buttons))
    else:
        await query.answer("❌ Aapne abhi tak channel join nahi kiya!", show_alert=True)

# --- ADMIN COMMAND ---
@app.on_message(filters.command("admin") & filters.user(ADMIN_ID))
async def admin_command(client, message):
    buttons = [
        [InlineKeyboardButton("➕ Add Balance", callback_data="admin_add_bal"), InlineKeyboardButton("📢 Broadcast", callback_data="admin_broadcast")],
        [InlineKeyboardButton("👥 All Users", callback_data="admin_users"), InlineKeyboardButton("⏳ Pending Withdraws", callback_data="admin_pending")],
        [InlineKeyboardButton("📢 Manage Channels", callback_data="admin_manage_channels")]
    ]
    await message.reply_text("👑 **Admin Panel**\n\nKya karna hai?", reply_markup=InlineKeyboardMarkup(buttons))

# --- CALLBACKS ---
@app.on_callback_query()
async def callbacks(client, query):
    uid = query.from_user.id
    data = query.data

    # ADMIN CHANNEL MANAGE
    if data == "admin_manage_channels":
        conn = get_db()
        cur = conn.cursor()
        cur.execute("SELECT id, channel_link, channel_id FROM channels")
        channels = cur.fetchall()
        conn.close()
        
        text = "📢 **Your Channels:**\n\n"
        buttons = []
        for ch in channels:
            text += f"ID: `{ch[2]}`\n"
            buttons.append([InlineKeyboardButton(f"❌ Remove {ch[2]}", callback_data=f"admin_rm_ch_{ch[2]}")])
        
        buttons.append([InlineKeyboardButton("➕ Add New Channel", callback_data="admin_add_ch_link")])
        buttons.append([InlineKeyboardButton("🔙 Back", callback_data="admin_back")])
        await query.message.edit_text(text if channels else "Koi channel nahi hai. Add karein:", reply_markup=InlineKeyboardMarkup(buttons))

    # 1. Pehle Link mangega
    elif data == "admin_add_ch_link":
        user_states[uid] = {"action": "admin_add_ch_link_state"}
        await query.message.edit_text("📢 **Channel ka Invite Link daalein** (jaise: https://t.me/+abcd):")

    # 2. Fir ID mangega
    elif data.startswith("admin_rm_ch_"):
        ch_id = data.split("_")[3]
        conn = get_db()
        cur = conn.cursor()
        cur.execute("DELETE FROM channels WHERE channel_id=%s", (ch_id,))
        conn.commit()
        conn.close()
        await query.message.edit_text(f"✅ Channel `{ch_id}` removed!")

    elif data == "admin_add_bal":
        user_states[uid] = {"action": "admin_add_bal_uid"}
        await query.message.edit_text("📝 Kis user ko balance dena hai? Uska **User ID** type karein:")

    elif data == "admin_broadcast":
        user_states[uid] = {"action": "admin_broadcast_msg"}
        await query.message.edit_text("📢 Sabhi users ko kya message bhejna hai? Type karein:")

    elif data == "admin_users":
        conn = get_db()
        cur = conn.cursor()
        cur.execute("SELECT user_id, balance FROM users")
        users = cur.fetchall()
        conn.close()
        text = f"👥 **Total Users: {len(users)}**\n\n"
        for u in users[:20]: text += f"ID: `{u[0]}` | Bal: ₹{u[1]}\n"
        await query.message.edit_text(text, reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Back", callback_data="admin_back")]]))

    elif data == "admin_pending":
        conn = get_db()
        cur = conn.cursor()
        cur.execute("SELECT user_id, amount FROM withdraws WHERE status='Pending'")
        withdraws = cur.fetchall()
        conn.close()
        if not withdraws:
            await query.message.edit_text("✅ Koi pending withdraw nahi hai.", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Back", callback_data="admin_back")]]))
            return
        text = "⏳ **Pending Withdraws:**\n\n"
        buttons = []
        for w in withdraws:
            text += f"User: `{w[0]}` | Amt: ₹{w[1]}\n"
            buttons.append([InlineKeyboardButton(f"✅ Approve {w[1]} ({w[0]})", callback_data=f"w_app_{w[0]}_{w[1]}")])
        buttons.append([InlineKeyboardButton("🔙 Back", callback_data="admin_back")])
        await query.message.edit_text(text, reply_markup=InlineKeyboardMarkup(buttons))

    elif data == "admin_back":
        buttons = [
            [InlineKeyboardButton("➕ Add Balance", callback_data="admin_add_bal"), InlineKeyboardButton("📢 Broadcast", callback_data="admin_broadcast")],
            [InlineKeyboardButton("👥 All Users", callback_data="admin_users"), InlineKeyboardButton("⏳ Pending Withdraws", callback_data="admin_pending")],
            [InlineKeyboardButton("📢 Manage Channels", callback_data="admin_manage_channels")]
        ]
        await query.message.edit_text("👑 **Admin Panel**\n\nKya karna hai?", reply_markup=InlineKeyboardMarkup(buttons))

    # DICE / USER CALLBACKS
    elif data == "play_menu":
        buttons = [[InlineKeyboardButton("₹5", callback_data="bet_5"), InlineKeyboardButton("₹10", callback_data="bet_10")], [InlineKeyboardButton("₹20", callback_data="bet_20"), InlineKeyboardButton("₹50", callback_data="bet_50")], [InlineKeyboardButton("🔙 Back", callback_data="back")]]
        await query.message.edit_text("🎮 **Dice Game**\n\nKitne rupaye ka bet lagana hai?", reply_markup=InlineKeyboardMarkup(buttons))
    
    elif data.startswith("bet_"):
        amt = int(data.split("_")[1])
        bal = get_bal(uid)
        if bal < amt:
            await query.answer(f"❌ Aapke paas ₹{amt} nahi hain!", show_alert=True)
            return
        user_states[uid] = {"bet_amt": amt}
        buttons = [[InlineKeyboardButton("🔴 Small (1-3)", callback_data="roll_s"), InlineKeyboardButton("🟢 Big (4-6)", callback_data="roll_b")], [InlineKeyboardButton("🔙 Back", callback_data="play_menu")]]
        await query.message.edit_text(f"🎲 **Bet: ₹{amt}**\n\nSmall ya Big chunein:", reply_markup=InlineKeyboardMarkup(buttons))

    elif data in ["roll_s", "roll_b"]:
        if uid not in user_states or "bet_amt" not in user_states[uid]:
            await query.answer("❌ Pehle amount chunein!", show_alert=True)
            return
        amt = user_states[uid]["bet_amt"]
        dice_msg = await client.send_dice(chat_id=query.message.chat.id, emoji="🎲")
        dice_value = dice_msg.dice.value
        res = "s" if dice_value <= 3 else "b"
        
        if data.split("_")[1] == res:
            win_amt = amt - 1 if amt < 10 else int(amt * 1.8)
            update_bal(uid, win_amt)
            msg = f"🎲 **Dice: {dice_value}**\n\n🎉 **Aap Jeet Gaye!**\n💰 ₹{win_amt} add hue."
        else:
            update_bal(uid, -amt)
            msg = f"🎲 **Dice: {dice_value}**\n\n❌ **Aap Haar Gaye!**\n💸 ₹{amt} kate."
        buttons = [[InlineKeyboardButton("🔙 Back", callback_data="back")]]
        await dice_msg.reply_text(msg, reply_markup=InlineKeyboardMarkup(buttons))
        del user_states[uid]

    elif data == "back":
        bal = get_bal(uid)
        buttons = [[InlineKeyboardButton("🎮 Play Dice", callback_data="play_menu")], [InlineKeyboardButton("💰 Deposit", callback_data="deposit"), InlineKeyboardButton("💸 Withdraw", callback_data="withdraw")], [InlineKeyboardButton("📜 Withdraw History", callback_data="history")]]
        await query.message.edit_text(f"🎲 **Dice Game**\n\n💰 Balance: ₹{bal}\n\nOption chunein:", reply_markup=InlineKeyboardMarkup(buttons))

    elif data == "history":
        conn = get_db()
        cur = conn.cursor()
        cur.execute("SELECT amount, status FROM withdraws WHERE user_id=%s ORDER BY id DESC LIMIT 5", (uid,))
        history = cur.fetchall()
        conn.close()
        if not history:
            await query.message.edit_text("📜 Aapki koi withdraw history nahi hai.", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Back", callback_data="back")]]))
            return
        text = "📜 **Withdraw History:**\n\n"
        for h in history: text += f"₹{h[0]} - **{h[1]}**\n"
        await query.message.edit_text(text, reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Back", callback_data="back")]]))

    elif data == "deposit":
        user_states[uid] = {"action": "deposit_amount"}
        await query.message.edit_text("💰 **Deposit**\n\nKitne rupaye add karne hain? (Sirf number type karein, jaise: 100)")

    elif data == "withdraw":
        bal = get_bal(uid)
        if bal < 5:
            await query.answer("❌ Min ₹5 chahiye!", show_alert=True)
            return
        user_states[uid] = {"action": "withdraw_amount"}
        await query.message.edit_text("💸 **Withdraw**\n\nKitne rupaye withdraw karne hain? (Sirf number type karein, jaise: 50)")

    elif data.startswith("w_app_"):
        _, t_uid, amt = data.split("_")
        t_uid = int(t_uid)
        amt = float(amt)
        update_bal(t_uid, amt)
        conn = get_db()
        cur = conn.cursor()
        cur.execute("UPDATE withdraws SET status='Success' WHERE user_id=%s AND amount=%s AND status='Pending'", (t_uid, amt))
        conn.commit()
        conn.close()
        await query.message.edit_text(f"✅ Approved ₹{amt} for user `{t_uid}`.")
        await client.send_message(t_uid, f"✅ Aapki ₹{amt} withdraw request approve ho gayi!")

    elif data.startswith("approve_") or data.startswith("reject_"):
        action, t_uid, amt = data.split("_")
        t_uid = int(t_uid)
        amt = float(amt)
        if action == "approve":
            update_bal(t_uid, amt)
            conn = get_db()
            cur = conn.cursor()
            cur.execute("UPDATE withdraws SET status='Success' WHERE user_id=%s AND amount=%s AND status='Pending'", (t_uid, abs(amt)))
            conn.commit()
            conn.close()
            await query.message.edit_text(f"✅ Approved! User `{t_uid}` ka balance ₹{amt} se badha.")
            await client.send_message(t_uid, f"✅ Aapki request approve ho gayi! ₹{amt} add hue.")
        else:
            conn = get_db()
            cur = conn.cursor()
            cur.execute("UPDATE withdraws SET status='Rejected' WHERE user_id=%s AND amount=%s AND status='Pending'", (t_uid, abs(amt)))
            conn.commit()
            conn.close()
            await query.message.edit_text(f"❌ Rejected! User `{t_uid}` ki request reject kar di gayi.")
            await client.send_message(t_uid, f"❌ Aapki request reject kar di gayi.")

# --- TEXT HANDLER ---
@app.on_message(filters.text & filters.private & ~filters.command(["start", "tip", "admin"]))
async def handle_text(client, message):
    uid = message.from_user.id
    text = message.text.strip()

    if uid not in user_states:
        return

    state = user_states[uid].get("action")

    # Channel Add: Step 1 (Link)
    if state == "admin_add_ch_link_state":
        if "t.me" in text:
            user_states[uid] = {"action": "admin_add_ch_id_state", "link": text}
            await message.reply_text("✅ Link saved! Ab **Channel ID** daalein (jaise: -1001234567890):")
        else:
            await message.reply_text("❌ Galat link. (https://t.me/... format me daalein)")

    # Channel Add: Step 2 (ID)
    elif state == "admin_add_ch_id_state":
        try:
            ch_id = int(text)
            chat = await client.get_chat(ch_id)
            link = user_states[uid]["link"]
            conn = get_db()
            cur = conn.cursor()
            cur.execute("INSERT INTO channels (channel_link, channel_id) VALUES (%s, %s) ON CONFLICT DO NOTHING", (link, str(ch_id)))
            conn.commit()
            conn.close()
            await message.reply_text(f"✅ Channel `{chat.title}` add ho gaya!")
            del user_states[uid]
        except Exception as e:
            await message.reply_text(f"❌ Error: {e}\nMake sure bot is Admin in that channel.")

    elif state == "admin_add_bal_uid":
        try:
            target = int(text)
            user_states[uid] = {"action": "admin_add_bal_amt", "target": target}
            await message.reply_text(f"User `{target}` ko kitne rupaye dene hain? (Sirf number)")
        except: await message.reply_text("❌ Galat User ID.")

    elif state == "admin_add_bal_amt":
        try:
            amt = float(text)
            target = user_states[uid]["target"]
            update_bal(target, amt)
            await message.reply_text(f"✅ User `{target}` ko ₹{amt} de diye gaye.")
            await client.send_message(target, f"🎁 Admin ne aapko ₹{amt} diye hain.")
            del user_states[uid]
        except: await message.reply_text("❌ Galat amount.")

    elif state == "admin_broadcast_msg":
        conn = get_db()
        cur = conn.cursor()
        cur.execute("SELECT user_id FROM users")
        users = cur.fetchall()
        conn.close()
        success = 0
        for u in users:
            try:
                await client.send_message(u[0], text)
                success += 1
            except: pass
        await message.reply_text(f"✅ Message {success} users ko bhej diya gaya.")
        del user_states[uid]

    elif state == "deposit_amount":
        try:
            amt = float(text)
            if amt < 10:
                await message.reply_text("❌ Minimum ₹10 add kar sakte hain.")
                return
            user_states[uid] = {"action": "deposit_utr", "amount": amt}
            qr_data = f"upi://pay?pa={ADMIN_UPI}&pn={PAYEE_NAME}&cu=INR&am={amt}"
            qr = qrcode.make(qr_data)
            bio = BytesIO(); bio.name = 'qr.png'; qr.save(bio, 'PNG'); bio.seek(0)
            await client.send_photo(message.chat.id, photo=bio, caption=f"💰 **Deposit ₹{amt}**\n\nQR scan karein aur payment karein.\nPayment ke baad **12-digit UTR** number yahan type karein.")
        except: await message.reply_text("❌ Galat number.")

    elif state == "deposit_utr":
        amt = user_states[uid]["amount"]
        if text.isdigit() and len(text) >= 10:
            admin_buttons = InlineKeyboardMarkup([[InlineKeyboardButton("✅ Approve", callback_data=f"approve_{uid}_{amt}"), InlineKeyboardButton("❌ Reject", callback_data=f"reject_{uid}_{amt}")]])
            await client.send_message(ADMIN_ID, f"🚨 **DEPOSIT REQUEST**\nUser: `{uid}`\nAmt: ₹{amt}\nUTR: `{text}`", reply_markup=admin_buttons)
            await message.reply_text("⏳ Admin ko request bhej di gayi. Wait karein.")
            del user_states[uid]
        else: await message.reply_text("❌ Galat UTR. 12-digit UTR type karein.")

    elif state == "withdraw_amount":
        try:
            amt = float(text)
            bal = get_bal(uid)
            if amt < 5:
                await message.reply_text("❌ Minimum ₹5 withdraw kar sakte hain.")
                return
            if amt > bal:
                await message.reply_text("❌ Aapke paas itna balance nahi hai.")
                return
            user_states[uid] = {"action": "withdraw_upi", "amount": amt}
            await message.reply_text(f"💸 **Withdraw ₹{amt}**\n\nApni UPI ID type karein (jaise: yourname@paytm)")
        except: await message.reply_text("❌ Galat number.")

    elif state == "withdraw_upi":
        amt = user_states[uid]["amount"]
        if "@" in text and " " not in text:
            set_upi(uid, text)
            conn = get_db()
            cur = conn.cursor()
            cur.execute("INSERT INTO withdraws (user_id, amount, status) VALUES (%s, %s, 'Pending')", (uid, amt))
            conn.commit()
            conn.close()
            admin_buttons = InlineKeyboardMarkup([[InlineKeyboardButton("✅ Approve", callback_data=f"w_app_{uid}_{amt}"), InlineKeyboardButton("❌ Reject", callback_data=f"reject_{uid}_{amt}")]])
            await client.send_message(ADMIN_ID, f"🚨 **WITHDRAW REQUEST**\nUser: `{uid}`\nAmt: ₹{amt}\nUPI: `{text}`", reply_markup=admin_buttons)
            await message.reply_text(f"✅ Request bhej di gayi. ₹{amt} approve hone par aayega.")
            del user_states[uid]
        else: await message.reply_text("❌ Galat UPI ID.")

# ================= START =================
if __name__ == "__main__":
    Thread(target=run_web, daemon=True).start()
    print("Bot Start Ho Raha Hai...")
    app.run()
