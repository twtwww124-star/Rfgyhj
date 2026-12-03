import os
import threading
import random
from flask import Flask
import telebot
from telebot.types import InlineKeyboardMarkup, InlineKeyboardButton, InlineQueryResultArticle, InputTextMessageContent
import yt_dlp

# --- الإعدادات الأساسية (عدّل هذين السطرين فقط) ---
TOKEN = ' 9213737086:AAHclnfuFW4SHYjy-nK2fwZSIwJnudzLtIs '
DEV_ID = 8010377478 # استبدل هذا الرقم برقم الـ ID الخاص بك

bot = telebot.TeleBot(TOKEN)
app = Flask(__name__)

# --- ذاكرة البوت ---
whispers = {}
whisper_logs = []
bot_active = True
anti_link = True
users_list = set()

custom_replies = {
    "السلام عليكم": "وعليكم السلام ورحمة الله وبركاته 🌹",
    "بوت": "نعم، أنا هنا! أرسل رابطاً للتحميل أو اكتب (العاب) للعب.",
    "هلا": "أهلاً وسهلاً بك يا غالي ✨"
}

# --- خادم الويب لمنصة Render ---
@app.route('/')
def home():
    return "البوت المتكامل يعمل بنجاح!"

def run_web():
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)

# --- 1. لوحة تحكم المطور ---
@bot.message_handler(commands=['panel', 'المطور'], func=lambda m: m.from_user.id == DEV_ID)
def dev_panel(message):
    markup = InlineKeyboardMarkup(row_width=2)
    status_text = "إيقاف البوت 🔴" if bot_active else "تشغيل البوت 🟢"
    link_text = "حماية الروابط: مفعلة 🛡️" if anti_link else "حماية الروابط: معطلة ⚠️"
    
    markup.add(
        InlineKeyboardButton(status_text, callback_data="dev_toggle"),
        InlineKeyboardButton(link_text, callback_data="dev_antilink"),
        InlineKeyboardButton("إضافة رد تلقائي ➕", callback_data="dev_add_reply"),
        InlineKeyboardButton("حذف رد تلقائي 🗑️", callback_data="dev_del_reply"),
        InlineKeyboardButton("سجل الهمسات 👁️", callback_data="dev_whispers"),
        InlineKeyboardButton("إحصائيات البوت 📊", callback_data="dev_stats"),
        InlineKeyboardButton("إذاعة للكل 📢", callback_data="dev_broadcast")
    )
    bot.reply_to(message, "🛠 **لوحة تحكم المطور الشاملة:**\nتحكم في كل إعدادات البوت من هنا:", reply_markup=markup, parse_mode="Markdown")

@bot.callback_query_handler(func=lambda call: call.data.startswith("dev_"))
def dev_callbacks(call):
    global bot_active, anti_link
    if call.from_user.id != DEV_ID:
        return
    
    if call.data == "dev_toggle":
        bot_active = not bot_active
        state = "مُفعّل ✅" if bot_active else "مُتوقف ⛔"
        bot.answer_callback_query(call.id, f"حالة البوت الآن: {state}")
        bot.edit_message_text(f"تم تحديث حالة البوت: **{state}**\nأرسل `/panel` للعودة للقائمة.", call.message.chat.id, call.message.message_id, parse_mode="Markdown")

    elif call.data == "dev_antilink":
        anti_link = not anti_link
        state = "مُفعّلة 🛡️" if anti_link else "مُعطّلة ⚠️"
        bot.answer_callback_query(call.id, f"حماية الروابط: {state}")
        bot.edit_message_text(f"حالة حماية الروابط في المجموعات: **{state}**\nأرسل `/panel` للعودة للقائمة.", call.message.chat.id, call.message.message_id, parse_mode="Markdown")

    elif call.data == "dev_add_reply":
        msg = bot.send_message(DEV_ID, "أرسل الكلمة التي تريد أن يرد عليها البوت (مثال: `صباح الخير`):", parse_mode="Markdown")
        bot.register_next_step_handler(msg, step_add_trigger)

    elif call.data == "dev_del_reply":
        if not custom_replies:
            bot.answer_callback_query(call.id, "لا توجد ردود مخصصة لحذفها.", show_alert=True)
            return
        replies_list = "\n".join([f"- `{k}`" for k in custom_replies.keys()])
        msg = bot.send_message(DEV_ID, f"الردود الحالية:\n{replies_list}\n\nأرسل الكلمة التي تريد حذف ردها:", parse_mode="Markdown")
        bot.register_next_step_handler(msg, step_del_reply)
        
    elif call.data == "dev_whispers":
        if not whisper_logs:
            bot.answer_callback_query(call.id, "لا توجد همسات مسجلة حالياً.", show_alert=True)
        else:
            last_10 = "\n---\n".join(whisper_logs[-10:])
            bot.send_message(DEV_ID, f"🕵️‍♂️ **آخر 10 همسات:**\n\n{last_10}", parse_mode="Markdown")
            bot.answer_callback_query(call.id)
            
    elif call.data == "dev_stats":
        bot.answer_callback_query(call.id, f"المستخدمين: {len(users_list)}\nالهمسات: {len(whisper_logs)}\nالردود المخصصة: {len(custom_replies)}", show_alert=True)
        
    elif call.data == "dev_broadcast":
        msg = bot.send_message(DEV_ID, "أرسل الآن الرسالة التي تريد إذاعتها لجميع مستخدمي البوت:")
        bot.register_next_step_handler(msg, process_broadcast)

def step_add_trigger(message):
    trigger = message.text.strip().lower()
    msg = bot.send_message(DEV_ID, f"ممتاز! الآن أرسل الرد الذي سيقوله البوت عندما يكتب أحد `{trigger}`:", parse_mode="Markdown")
    bot.register_next_step_handler(msg, lambda m: step_save_reply(m, trigger))

def step_save_reply(message, trigger):
    custom_replies[trigger] = message.text
    bot.reply_to(message, f"✅ تم حفظ الرد بنجاح!\nالكلمة: `{trigger}`\nالرد: {message.text}", parse_mode="Markdown")

def step_del_reply(message):
    trigger = message.text.strip().lower()
    if trigger in custom_replies:
        del custom_replies[trigger]
        bot.reply_to(message, f"🗑️ تم حذف الرد الخاص بكلمة `{trigger}` بنجاح.", parse_mode="Markdown")
    else:
        bot.reply_to(message, "❌ هذه الكلمة غير موجودة في قائمة الردود.")

def process_broadcast(message):
    count = 0
    for user_id in users_list:
        try:
            bot.send_message(user_id, f"📢 **رسالة من المطور:**\n\n{message.text}", parse_mode="Markdown")
            count += 1
        except:
            pass
    bot.reply_to(message, f"✅ تم إرسال الإذاعة إلى {count} مستخدم.")

# --- 2. ميزة الهمسة السرية ---
@bot.inline_handler(lambda query: len(query.query) > 0)
def inline_whisper(inline_query):
    try:
        parts = inline_query.query.split(' ', 1)
        if len(parts) < 2:
            return
        
        target = parts[0].replace('@', '').lower()
        secret_text = parts[1]
        sender_name = inline_query.from_user.first_name
        sender_id = inline_query.from_user.id
        
        whisper_id = str(random.randint(10000, 99999))
        whispers[whisper_id] = {
            'sender_id': sender_id,
            'sender_name': sender_name,
            'target': target,
            'text': secret_text
        }
        
        log_entry = f"من: {sender_name} (`{sender_id}`)\nإلى: @{target}\nالهمسة: {secret_text}"
        whisper_logs.append(log_entry)
        try:
            bot.send_message(DEV_ID, f"👁️ **همسة جديدة:**\n{log_entry}", parse_mode="Markdown")
        except:
            pass

        markup = InlineKeyboardMarkup()
        markup.add(InlineKeyboardButton("اقرأ الهمسة 🔒", callback_data=f"read_w_{whisper_id}"))
        
        result = InlineQueryResultArticle(
            id=whisper_id,
            title=f"إرسال همسة سرية إلى @{target}",
            description="اضغط هنا لإرسال الهمسة في المحادثة",
            input_message_content=InputTextMessageContent(f"🤫 هناك همسة سرية موجهة إلى **@{target}**\nلا يمكن لأحد قراءتها غيره."),
            reply_markup=markup
        )
        bot.answer_inline_query(inline_query.id, [result], cache_time=1)
    except:
        pass

@bot.callback_query_handler(func=lambda call: call.data.startswith("read_w_"))
def read_whisper(call):
    w_id = call.data.split("_")[2]
    w_data = whispers.get(w_id)
    
    if not w_data:
        bot.answer_callback_query(call.id, "عذراً، هذه الهمسة قديمة.", show_alert=True)
        return
    
    user_username = (call.from_user.username or "").lower()
    user_id = str(call.from_user.id)
    
    if user_username == w_data['target'] or user_id == w_data['target'] or call.from_user.id == w_data['sender_id'] or call.from_user.id == DEV_ID:
        bot.answer_callback_query(call.id, f"الهمسة: {w_data['text']}", show_alert=True)
    else:
        bot.answer_callback_query(call.id, "🚫 هذه الهمسة ليست موجهة لك!", show_alert=True)

# --- 3. الألعاب التفاعلية ---
@bot.message_handler(func=lambda m: bot_active and m.text in ["العاب", "ألعاب", "كت", "تويت", "حزورة", "نسبة الحب", "حظي"])
def games_handler(message):
    text = message.text
    if text in ["العاب", "ألعاب"]:
        bot.reply_to(message, "🎮 **قائمة الألعاب المتاحة:**\n- اكتب `كت` أو `تويت` لأسئلة الصراحة.\n- اكتب `حزورة` للألغاز.\n- اكتب `حظي` لمعرفة نسبة حظك اليوم!")
    
    elif text in ["كت", "تويت"]:
        questions = [
            "ما هو أكثر شيء ندمت عليه في حياتك؟",
            "لو ربحت مليون دولار الآن، ما هو أول شيء ستشتريه؟",
            "ما هي الصفة التي تكرهها في نفسك؟",
            "من هو الشخص الذي لا تستطيع رفض طلب له؟",
            "ما هو الموقف المحرج الذي لا تنساه أبداً؟"
        ]
        bot.reply_to(message, f"🎲 **سؤال كت تويت:**\n\n{random.choice(questions)}", parse_mode="Markdown")
        
    elif text == "حزورة":
        riddles = [
            "ما هو الشيء الذي يكتب ولا يقرأ؟ (الجواب: القلم)",
            "ما هو الشيء الذي كلما أخذت منه كبر؟ (الجواب: الحفرة)",
            "له أسنان ولا يعض، ما هو؟ (الجواب: المشط)",
            "يمشي بلا رجلين ويبكي بلا عينين، ما هو؟ (الجواب: السحاب)"
        ]
        bot.reply_to(message, f"🧩 **حزورة:**\n\n{random.choice(riddles)}", parse_mode="Markdown")
        
    elif text in ["حظي", "نسبة الحب"]:
        luck = random.randint(1, 100)
        bot.reply_to(message, f"🍀 نسبة {text} لـ {message.from_user.first_name} اليوم هي: **{luck}%**", parse_mode="Markdown")

# --- 4. إدارة المجموعات ---
@bot.message_handler(content_types=['new_chat_members'])
def welcome_new_member(message):
    if not bot_active: return
    for member in message.new_chat_members:
        bot.reply_to(message, f"أهلاً بك يا {member.first_name} في مجموعتنا! نتمنى لك وقتاً ممتعاً 🌹")

@bot.message_handler(func=lambda m: bot_active and m.reply_to_message and m.text in ["حظر", "طرد", "كتم", "الغاء الكتم"])
def group_moderation(message):
    chat_member = bot.get_chat_member(message.chat.id, message.from_user.id)
    if chat_member.status not in ['administrator', 'creator'] and message.from_user.id != DEV_ID:
