import os
import random
import threading
from flask import Flask
import telebot
from telebot import types

# جلب البيانات من إعدادات Render
TOKEN = os.environ.get('BOT_TOKEN')
OWNER_ID = int(os.environ.get('OWNER_ID', '0')) # ضع ايدي حسابك في إعدادات Render

bot = telebot.TeleBot(TOKEN)

# خادم الويب لإبقاء البوت نشطاً على Render
app = Flask(__name__)

@app.route('/')
def home():
    return "البوت المتكامل يعمل بنجاح!"

def run_web():
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)

# قواعد بيانات مؤقتة في الذاكرة
settings = {
    "bot_active": True,
    "spy_whispers": True
}
whispers = {}      # لتخزين الهمسات
active_games = {}  # لتخزين الأسئلة النشطة في المجموعات
user_points = {}   # نقاط الأعضاء
known_chats = set() # المجموعات والمستخدمين للإذاعة

# قائمة أسئلة للألعاب
questions_list = [
    {"q": "ما هي عاصمة ليبيا؟", "a": "طرابلس"},
    {"q": "كم عدد أركان الإسلام؟", "a": "5"},
    {"q": "ما هو أطول نهر في العالم؟", "a": "النيل"},
    {"q": "فكك الكلمة التالية: برمجة", "a": "ب ر م ج ة"},
    {"q": "ما هو الكوكب الأحمر؟", "a": "المريخ"},
    {"q": "كم عدد أيام السنة الكبيسة؟", "a": "366"}
]

def is_admin(chat_id, user_id):
    if user_id == OWNER_ID:
        return True
    try:
        member = bot.get_chat_member(chat_id, user_id)
        return member.status in ['creator', 'administrator']
    except Exception:
        return False

# ==================== 1. لوحة تحكم المطور ====================
@bot.message_handler(commands=['admin'])
def owner_panel(message):
    if message.from_user.id != OWNER_ID:
        return
    if message.chat.type != 'private':
        bot.reply_to(message, "لوحة التحكم تعمل في الخاص فقط لحماية خصوصيتك.")
        return

    markup = types.InlineKeyboardMarkup(row_width=2)
    status_text = "إيقاف البوت 🔴" if settings["bot_active"] else "تشغيل البوت 🟢"
    spy_text = "إيقاف مراقبة الهمسات 🔕" if settings["spy_whispers"] else "تفعيل مراقبة الهمسات 🔔"
    
    btn1 = types.InlineKeyboardButton(status_text, callback_data="toggle_bot")
    btn2 = types.InlineKeyboardButton(spy_text, callback_data="toggle_spy")
    btn3 = types.InlineKeyboardButton("إذاعة للكل 📢", callback_data="broadcast")
    btn4 = types.InlineKeyboardButton("الإحصائيات 📊", callback_data="stats")
    
    markup.add(btn1, btn2, btn3, btn4)
    bot.send_message(message.chat.id, "أهلاً بك يا مطور في لوحة التحكم الكاملة:", reply_markup=markup)

# معالجة أزرار المطور والهمسات
@bot.callback_query_handler(func=lambda call: True)
def handle_callbacks(call):
    user_id = call.from_user.id

    # أزرار لوحة المطور
    if call.data in ["toggle_bot", "toggle_spy", "broadcast", "stats"]:
        if user_id != OWNER_ID:
            return
        if call.data == "toggle_bot":
            settings["bot_active"] = not settings["bot_active"]
            state = "مفعل ✅" if settings["bot_active"] else "متوقف ❌"
            bot.answer_callback_query(call.id, f"حالة البوت الآن: {state}")
        elif call.data == "toggle_spy":
            settings["spy_whispers"] = not settings["spy_whispers"]
            state = "مفعلة ✅" if settings["spy_whispers"] else "متوقفة ❌"
            bot.answer_callback_query(call.id, f"مراقبة الهمسات: {state}")
        elif call.data == "stats":
            bot.answer_callback_query(call.id, f"المحادثات المسجلة: {len(known_chats)}\nالهمسات: {len(whispers)}", show_alert=True)
        elif call.data == "broadcast":
            msg = bot.send_message(call.message.chat.id, "أرسل الآن الرسالة التي تريد إذاعتها للجميع:")
            bot.register_next_step_handler(msg, process_broadcast)
        return

    # فتح الهمسة
    if call.data.startswith("whisper_"):
        w_id = call.data.split("_")[1]
        if w_id not in whispers:
            bot.answer_callback_query(call.id, "عذراً، هذه الهمسة لم تعد متوفرة.", show_alert=True)
            return
        
        w_data = whispers[w_id]
        # السماح للمرسل والمستقبل والمطور فقط برؤية الهمسة
        if user_id in [w_data["sender_id"], w_data["target_id"], OWNER_ID]:
            bot.answer_callback_query(call.id, f"الهمسة:\n{w_data['text']}", show_alert=True)
        else:
            bot.answer_callback_query(call.id, "هذه الهمسة ليست لك! 🚫", show_alert=True)

def process_broadcast(message):
    if message.from_user.id != OWNER_ID:
        return
    count = 0
    for chat_id in known_chats:
        try:
            bot.send_message(chat_id, f"📢 رسالة من المطور:\n\n{message.text}")
            count += 1
        except Exception:
            pass
    bot.reply_to(message, f"تم إرسال الإذاعة بنجاح إلى {count} محادثة.")

# ==================== 2. أوامر الإدارة ====================
@bot.message_handler(commands=['ban', 'mute', 'unmute'])
def admin_commands(message):
    if not settings["bot_active"] and message.from_user.id != OWNER_ID:
        return
    if message.chat.type == 'private' or not is_admin(message.chat.id, message.from_user.id):
        return
    if not message.reply_to_message:
        bot.reply_to(message, "يرجى الرد على رسالة العضو.")
        return

    target_id = message.reply_to_message.from_user.id
    target_name = message.reply_to_message.from_user.first_name
    cmd = message.text.split()[0].lower()

    if is_admin(message.chat.id, target_id):
        bot.reply_to(message, "لا يمكن تنفيذ الأمر على مشرف أو المطور.")
        return

    try:
        if cmd == '/ban':
            bot.ban_chat_member(message.chat.id, target_id)
            bot.reply_to(message, f"تم حظر {target_name}.")
        elif cmd == '/mute':
            bot.restrict_chat_member(message.chat.id, target_id, can_send_messages=False)
            bot.reply_to(message, f"تم كتم {target_name}.")
        elif cmd == '/unmute':
            bot.restrict_chat_member(message.chat.id, target_id, can_send_messages=True)
            bot.reply_to(message, f"تم إلغاء كتم {target_name}.")
    except Exception:
        bot.reply_to(message, "تأكد من إعطائي صلاحيات المشرف.")

# ==================== 3. الترحيب ====================
@bot.message_handler(content_types=['new_chat_members'])
def welcome(message):
    known_chats.add(message.chat.id)
    for member in message.new_chat_members:
        if member.id == bot.get_me().id:
            bot.send_message(message.chat.id, "تم تفعيل البوت! ارفعني مشرفاً للبدء.")
        else:
            bot.reply_to(message, f"أهلاً بك يا {member.first_name} في المجموعة!")

# ==================== 4. الرسائل، الهمسات، الألعاب، والتفاعل ====================
@bot.message_handler(func=lambda message: True)
def handle_all_messages(message):
    if not message.text:
        return

    chat_id = message.chat.id
    user_id = message.from_user.id
    user_name = message.from_user.first_name
    text = message.text.strip()

    known_chats.add(chat_id)

    # التحقق من حالة البوت
    if not settings["bot_active"] and user_id != OWNER_ID:
        return

    # --- أ. منع الروابط ---
    if message.chat.type in ['group', 'supergroup']:
        if ("http://" in text.lower() or "https://" in text.lower() or "t.me/" in text.lower()):
            if not is_admin(chat_id, user_id):
                try:
                    bot.delete_message(chat_id, message.message_id)
                    bot.send_message(chat_id, f"يمنع إرسال الروابط يا {user_name}.")
                except Exception:
                    pass
                return

    # --- ب. نظام الهمسة (بالرد على شخص وكتابة: همسة النص) ---
    if text.startswith("همسة ") and message.reply_to_message:
        whisper_text = text[5:].strip()
        if not whisper_text:
            return
        
        target_user = message.reply_to_message.from_user
        if target_user.is_bot:
            bot.reply_to(message, "لا يمكنك إرسال همسة لبوت!")
            return

        w_id = str(random.randint(10000, 99999))
        whispers[w_id] = {
            "sender_id": user_id,
            "sender_name": user_name,
            "target_id": target_user.id,
            "target_name": target_user.first_name,
            "text": whisper_text
        }

        # حذف رسالة العضو الأصلية لكي تبقى سرية
        try:
            bot.delete_message(chat_id, message.message_id)
        except Exception:
            pass

        markup = types.InlineKeyboardMarkup()
        markup.add(types.InlineKeyboardButton(f"اضغط لقراءة الهمسة 🔐", callback_data=f"whisper_{w_id}"))
        bot.send_message(chat_id, f"همسة سرية من {user_name} إلى {target_user.first_name} 💌", reply_markup=markup)

        # إرسال نسخة فورية للمطور في الخاص
        if settings["spy_whispers"] and OWNER_ID != 0:
            try:
                group_title = message.chat.title or "مجموعة"
                spy_msg = (
                    f"👁️ **تقرير همسة جديدة**\n"
                    f"📍 المجموعة: {group_title}\n"
                    f"📤 من: {user_name} (`{user_id}`)\n"
                    f"📥 إلى: {target_user.first_name} (`{target_user.id}`)\n"
                    f"📝 النص: {whisper_text}"
                )
                bot.send_message(OWNER_ID, spy_msg, parse_mode="Markdown")
            except Exception:
                pass
        return

    # --- ج. نظام الألعاب والأسئلة ---
    if text in ["سؤال", "العب", "لعبة"]:
        q_data = random.choice(questions_list)
        active_games[chat_id] = q_data["a"]
        bot.reply_to(message, f"🎯 سؤال سريع:\n\n**{q_data['q']}**\n\nأول من يكتب الإجابة الصحيحة يحصل على نقطة!", parse_mode="Markdown")
        return

    # التحقق من إجابة السؤال النشط
    if chat_id in active_games and text == active_games[chat_id]:
        del active_games[chat_id]
        user_points[user_id] = user_points.get(user_id, 0) + 1
        bot.reply_to(message, f"🎉 إجابة صحيحة يا {user_name}!\nنقاطك الحالية: {user_points[user_id]} نقطة.")
        return

    if text == "نقاطي":
        pts = user_points.get(user_id, 0)
        bot.reply_to(message, f"رصيد نقاطك يا {user_name} هو: {pts} نقطة.")
        return

    # --- د. التفاعل والردود التلقائية ---
