import os
import threading
from flask import Flask
import telebot

TOKEN = os.environ.get('BOT_TOKEN')
bot = telebot.TeleBot(TOKEN)

# خادم الويب لإبقاء البوت نشطاً على Render
app = Flask(__name__)

@app.route('/')
def home():
    return "بوت إدارة المجموعات يعمل بنجاح!"

def run_web():
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)

# دالة للتحقق مما إذا كان المستخدم مشرفاً
def is_admin(chat_id, user_id):
    member = bot.get_chat_member(chat_id, user_id)
    return member.status in ['creator', 'administrator']

# 1. الترحيب بالأعضاء الجدد
@bot.message_handler(content_types=['new_chat_members'])
def welcome_new_member(message):
    for new_member in message.new_chat_members:
        if new_member.id == bot.get_me().id:
            bot.send_message(message.chat.id, "شكراً لإضافتي! يرجى رفعي مشرفاً لتفعيل الحماية والإدارة.")
        else:
            name = new_member.first_name
            bot.reply_to(message, f"أهلاً بك يا {name} في مجموعتنا! نتمنى لك وقتاً ممتعاً.")

# 2. أوامر الإدارة (حظر، كتم، إلغاء كتم) بالرد على رسالة العضو
@bot.message_handler(commands=['ban', 'mute', 'unmute'])
def admin_commands(message):
    if message.chat.type == 'private':
        return
    if not is_admin(message.chat.id, message.from_user.id):
        bot.reply_to(message, "عذراً، هذا الأمر للمشرفين فقط.")
        return
    if not message.reply_to_message:
        bot.reply_to(message, "يرجى الرد على رسالة العضو لتنفيذ الأمر.")
        return

    target_id = message.reply_to_message.from_user.id
    target_name = message.reply_to_message.from_user.first_name
    command = message.text.split()[0].lower()

    if is_admin(message.chat.id, target_id):
        bot.reply_to(message, "لا يمكنني تنفيذ هذا الإجراء على مشرف آخر.")
        return

    try:
        if command == '/ban':
            bot.ban_chat_member(message.chat.id, target_id)
            bot.reply_to(message, f"تم حظر العضو {target_name} من المجموعة.")
        elif command == '/mute':
            bot.restrict_chat_member(message.chat.id, target_id, can_send_messages=False)
            bot.reply_to(message, f"تم كتم العضو {target_name}.")
        elif command == '/unmute':
            bot.restrict_chat_member(message.chat.id, target_id, can_send_messages=True)
            bot.reply_to(message, f"تم إلغاء الكتم عن {target_name}.")
    except Exception:
        bot.reply_to(message, "تأكد من إعطائي صلاحيات المشرف الكاملة لتنفيذ الأمر.")

# 3. الحماية والتفاعل داخل المجموعة
@bot.message_handler(func=lambda message: True)
def group_interaction(message):
    if not message.text:
        return

    text = message.text.lower()
    chat_id = message.chat.id
    user_id = message.from_user.id

    # منع الروابط لغير المشرفين
    if message.chat.type in ['group', 'supergroup']:
        if ("http://" in text or "https://" in text or "t.me/" in text):
            if not is_admin(chat_id, user_id):
                try:
                    bot.delete_message(chat_id, message.message_id)
                    bot.send_message(chat_id, f"يمنع إرسال الروابط هنا يا {message.from_user.first_name}.")
                except Exception:
                    pass
                return

    # ردود تفاعلية بسيطة
    if text in ["السلام عليكم", "سلام"]:
        bot.reply_to(message, "وعليكم السلام ورحمة الله وبركاته، أهلاً بك!")
    elif text == "بوت":
        bot.reply_to(message, "نعم، أنا هنا وفي الخدمة!")
    elif text == "القوانين":
        bot.reply_to(message, "قوانين المجموعة:\n1. الاحترام المتبادل.\n2. يمنع إرسال الروابط والإعلانات.")

if __name__ == '__main__':
    threading.Thread(target=run_web).start()
    bot.infinity_polling()
