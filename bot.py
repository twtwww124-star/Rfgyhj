import os
import uuid
import random
from threading import Thread
from flask import Flask
from telegram import Update, ChatPermissions, InlineKeyboardButton, InlineKeyboardMarkup, InlineQueryResultArticle, InputTextMessageContent
from telegram.ext import Application, CommandHandler, MessageHandler, InlineQueryHandler, CallbackQueryHandler, filters, ContextTypes

TOKEN = os.environ.get("BOT_TOKEN")

# ضع هنا أرقام الـ ID الخاصة بالمطورين
DEVELOPERS = [8010377478]

web_app = Flask(__name__)

@web_app.route('/')
def home():
    return "Bot is running!"

def run_web():
    port = int(os.environ.get("PORT", 8080))
    web_app.run(host="0.0.0.0", port=port)

# قواعد بيانات الذاكرة
active_groups = set()
whispers = {}
games_xo = {}

QUESTIONS = [
    {"q": "ما هي عاصمة ليبيا؟", "options": ["طرابلس", "بنغازي", "مصراتة"], "ans": 0},
    {"q": "كم عدد كواكب المجموعة الشمسية؟", "options": ["7", "8", "9"], "ans": 1},
    {"q": "ما هو أسرع حيوان بري في العالم؟", "options": ["الأسد", "الفهد", "النمر"], "ans": 1}
]

def is_dev(user_id: int) -> bool:
    return user_id in DEVELOPERS

async def is_admin(update: Update, context: ContextTypes.DEFAULT_TYPE) -> bool:
    if is_dev(update.effective_user.id):
        return True
    if update.effective_chat.type == "private":
        return True
    member = await context.bot.get_chat_member(update.effective_chat.id, update.effective_user.id)
    return member.status in ['administrator', 'creator']

# --- 1. تفعيل وتعطيل البوت في المجموعات ---
async def activate_bot(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_chat.type == "private":
        return await update.message.reply_text("هذا الأمر يستخدم داخل المجموعات فقط.")
    if not await is_admin(update, context):
        return await update.message.reply_text("⛔ هذا الأمر للمشرفين أو المطور فقط.")
    
    chat_id = update.effective_chat.id
    active_groups.add(chat_id)
    await update.message.reply_text("✅ **تم تفعيل البوت في هذه المجموعة بنجاح!**\nاكتب `/menu` أو `الاوامر` لعرض لوحة التحكم.")

async def deactivate_bot(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_chat.type == "private":
        return
    if not await is_admin(update, context):
        return
    
    chat_id = update.effective_chat.id
    active_groups.discard(chat_id)
    await update.message.reply_text("⏸️ **تم تعطيل البوت في هذه المجموعة.** (لإعادة التفعيل اكتب `/activate` أو `تفعيل`).")

def check_active(update: Update) -> bool:
    if update.effective_chat.type == "private":
        return True
    return update.effective_chat.id in active_groups

# --- 2. إضافة أسئلة من داخل التليجرام ---
async def add_question(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_dev(update.effective_user.id):
        return await update.message.reply_text("⛔ إضافة الأسئلة متاحة للمطورين فقط.")
    
    # الصيغة: /addq السؤال | خيار1 | خيار2 | خيار3 | رقم_الاجابة_الصحيحة(1 أو 2 أو 3)
    raw = " ".join(context.args)
    parts = [p.strip() for p in raw.split("|")]
    if len(parts) != 5 or not parts[4].isdigit() or int(parts[4]) not in:
        return await update.message.reply_text(
            "⚠️ **طريقة إضافة سؤال جديد:**\n"
            "انسخ المثال التالي وعدله:\n"
            "`/addq ما هو أطول نهر في العالم؟ | النيل | الأمازون | الفرات | 1`",
            parse_mode="Markdown"
        )
    
    QUESTIONS.append({
        "q": parts[0],
        "options": [parts[1], parts[2], parts[3]],
        "ans": int(parts[4]) - 1
    })
    await update.message.reply_text(f"✅ تم إضافة السؤال بنجاح! إجمالي الأسئلة الآن: {len(QUESTIONS)}")

# --- 3. لوحة التحكم الرئيسية ---
async def menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not check_active(update):
        return

    user_id = update.effective_user.id
    keyboard = [
        [InlineKeyboardButton("❓ سؤال ثقافي", callback_data="menu_quiz"),
         InlineKeyboardButton("🎮 لعبة X / O", callback_data="menu_xo")],
        [InlineKeyboardButton("🎲 حجر النرد / روليت", callback_data="menu_dice"),
         InlineKeyboardButton("🤫 إرسال همسة لعضو", callback_data="menu_whisper_help")],
        [InlineKeyboardButton("🛡️ أوامر إدارة المجموعة", callback_data="menu_admin_help")]
    ]
    
    if is_dev(user_id):
        keyboard.append([InlineKeyboardButton("👑 لوحة المطور (مراقبة الهمسات والأسئلة)", callback_data="menu_dev")])

    reply_markup = InlineKeyboardMarkup(keyboard)
    text = "🎛️ **لوحة تحكم البوت التفاعلية**\nاختر القسم المطلوب من الأزرار بالأسفل:"
    
    if update.message:
        await update.message.reply_text(text, reply_markup=reply_markup, parse_mode="Markdown")
    elif update.callback_query:
        await update.callback_query.edit_message_text(text, reply_markup=reply_markup, parse_mode="Markdown")

# --- 4. نظام الأسئلة ---
async def send_quiz(query):
    q_idx = random.randint(0, len(QUESTIONS) - 1)
    q_data = QUESTIONS[q_idx]
    
    keyboard = []
    for i, opt in enumerate(q_data["options"]):
        keyboard.append([InlineKeyboardButton(opt, callback_data=f"ans_{q_idx}_{i}")])
    keyboard.append([InlineKeyboardButton("🔙 رجوع للقائمة", callback_data="back_menu")])
    
    await query.edit_message_text(
        f"❓ **السؤال:**\n{q_data['q']}",
        reply_markup=InlineKeyboardMarkup(keyboard),
        parse_mode="Markdown"
    )

# --- 5. لعبة X / O ---
def build_xo_board(game_id):
    board = games_xo[game_id]["board"]
    keyboard = []
    for r in range(3):
        row_btns = []
        for c in range(3):
            idx = r * 3 + c
            symbol = board[idx] if board[idx] != "" else "⬜"
            row_btns.append(InlineKeyboardButton(symbol, callback_data=f"xo_{game_id}_{idx}"))
        keyboard.append(row_btns)
    return InlineKeyboardMarkup(keyboard)

def check_xo_winner(b):
    wins = [(0,1,2), (3,4,5), (6,7,8), (0,3,6), (1,4,7), (2,5,8), (0,4,8), (2,4,6)]
    for x, y, z in wins:
        if b[x] == b[y] == b[z] and b[x] != "":
            return b[x]
    if "" not in b:
        return "Draw"
    return None

# --- 6. معالج الأزرار ---
async def button_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    data = query.data
    user = query.from_user

    if data == "back_menu":
        await menu(update, context)

    elif data == "menu_whisper_help":
        bot_username = context.bot.username
        keyboard = [
            [InlineKeyboardButton("✍️ اكتب همسة الآن", switch_inline_query_current_chat="@يوزر_العضو رسالتك هنا")],
            [InlineKeyboardButton("🔙 رجوع للقائمة", callback_data="back_menu")]
        ]
        msg = (
            "🤫 **طريقة إرسال همسة سرية بين الأعضاء:**\n\n"
            f"1. في شريط الكتابة بالمجموعة اكتب: `@{bot_username}`\n"
            "2. اترك مسافة واكتب يوزر العضو المستلم مثل `@Ahmed`\n"
            "3. اترك مسافة واكتب رسالتك، ثم اختر النتيجة التي ستظهر.\n"
            "🔒 *لن يتمكن أحد من قراءة الهمسة سوى المرسل والمستلم (والمطور).*"
        )
        await query.edit_message_text(msg, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="Markdown")

    elif data == "menu_admin_help":
        keyboard = [[InlineKeyboardButton("🔙 رجوع للقائمة", callback_data="back_menu")]]
        msg = (
            "🛡️ **أوامر إدارة وتفعيل المجموعة:**\n\n"
            "• `تفعيل` أو `/activate` : تفعيل عمل البوت في المجموعة\n"
            "• `تعطيل` أو `/deactivate` : إيقاف البوت مؤقتاً\n"
            "• `/ban` (بالرد) : طرد العضو\n"
            "• `/mute` (بالرد) : كتم العضو\n"
            "• `/unmute` (بالرد) : فك الكتم عن العضو"
        )
        await query.edit_message_text(msg, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="Markdown")

    elif data == "menu_dev":
        if not is_dev(user.id):
            return await query.answer("⛔ للمطورين فقط!", show_alert=True)
        
        keyboard = [
            [InlineKeyboardButton("📜 عرض سجل آخر الهمسات", callback_data="dev_whispers_log")],
            [InlineKeyboardButton("➕ شرح إضافة سؤال جديد", callback_data="dev_addq_help")],
            [InlineKeyboardButton("🔙 رجوع للقائمة", callback_data="back_menu")]
        ]
        msg = (
            "👑 **لوحة تحكم المطور:**\n\n"
            f"• عدد المجموعات المفعلة: `{len(active_groups)}`\n"
            f"• عدد الأسئلة المسجلة: `{len(QUESTIONS)}`\n"
            f"• عدد الهمسات النشطة: `{len(whispers)}`\n\n"
            "💡 *ملاحظة: يمكنك الضغط على زر (إظهار الهمسة 🔒) أو زر (حذف 🗑️) في أي همسة داخل المجموعة لقراءتها أو مسحها مباشرة.*"
        )
        await query.edit_message_text(msg, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="Markdown")

    elif data == "dev_whispers_log":
        if not is_dev(user.id):
            return await query.answer("⛔ للمطورين فقط!", show_alert=True)
        
        if not whispers:
            await query.answer("لا توجد همسات مسجلة حالياً.", show_alert=True)
        else:
            log_text = "📜 **آخر الهمسات المرسلة بين الأعضاء:**\n\n"
            for wid, w in list(whispers.items())[-10:]:
                log_text += f"• من `{w['sender_name']}` إلى `@{w['target_username']}`:\n  💬 {w['text']}\n\n"
            keyboard = [[InlineKeyboardButton("🔙 رجوع للوحة المطور", callback_data="menu_dev")]]
            await query.edit_message_text(log_text, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="Markdown")

    elif data == "dev_addq_help":
        if not is_dev(user.id):
            return
        keyboard = [[InlineKeyboardButton("🔙 رجوع للوحة المطور", callback_data="menu_dev")]]
        msg = (
            "➕ **طريقة إضافة سؤال جديد من داخل المجموعة أو الخاص:**\n\n"
            "أرسل الأمر بالشكل التالي:\n"
            "`/addq نص السؤال | الخيار الأول | الخيار الثاني | الخيار الثالث | رقم الإجابة الصحيحة`\n\n"
            "**مثال عملي:**\n"
            "`/addq كم عدد أركان الإسلام؟ | 4 | 5 | 6 | 2`"
        )
