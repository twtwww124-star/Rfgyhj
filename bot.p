import telebot
import os
from flask import Flask
from threading import Thread

TOKEN = "9213737086:AAHclnfuFW4SHYjy-nK2fwZSIwJnudzLtIs"
bot = telebot.TeleBot(TOKEN)

# أمر الترحيب عند إرسال /start
@bot.message_handler(commands=['start'])
def send_welcome(message):
    bot.reply_to(message, "أهلاً بك! البوت يعمل بنجاح على Render 🚀")

# الرد على أي رسالة نصية
@bot.message_handler(func=lambda message: True)
def echo_all(message):
    bot.reply_to(message, "لقد أرسلت: " + message.text)

# كود خادم ويب بسيط لإبقاء Render يعمل مجاناً
app = Flask(__name__)

@app.route('/')
def home():
    return "البوت شغال!"

def run():
    port = int(os.environ.get("PORT", 8080))
    app.run(host='0.0.0.0', port=port)

Thread(target=run).start()
bot.infinity_polling()
