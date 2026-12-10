import os
from flask import Flask, request
import telebot

# Yahan apna naya token daalein
BOT_TOKEN = os.environ.get('BOT_TOKEN', '9082699192:AAF9es1M5ruDKr0r7ArwSL_KPJdeVDinwrU')
# Render aapko ek URL dega, usko yahan daalna hoga
RENDER_EXTERNAL_URL = os.environ.get('RENDER_EXTERNAL_URL', 'https://your-app.onrender.com')

bot = telebot.TeleBot(BOT_TOKEN)
app = Flask(__name__)

@bot.message_handler(commands=['start'])
def send_welcome(message):
    bot.reply_to(message, "Welcome! Aapne bot start kar liya hai. Ab aap website se game khel sakte hain.")

# Telegram se aane wale messages yahan aayenge
@app.route('/' + BOT_TOKEN, methods=['POST'])
def getMessage():
    json_string = request.get_data().decode('utf-8')
    update = telebot.types.Update.de_json(json_string)
    bot.process_new_updates([update])
    return "!", 200

# Jab Render par server chalu ho, toh webhook set karein
@app.route("/")
def webhook():
    bot.remove_webhook()
    bot.set_webhook(url=RENDER_EXTERNAL_URL + '/' + BOT_TOKEN)
    return "Webhook set!", 200

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get('PORT', 5000)))
