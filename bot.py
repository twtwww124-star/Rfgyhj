import os
import uuid
import random
from threading import Thread
from flask import Flask
from telegram import Update, ChatPermissions, InlineKeyboardButton, InlineKeyboardMarkup, InlineQueryResultArticle, InputTextMessageContent
from telegram.ext import Application, CommandHandler, MessageHandler, InlineQueryHandler, CallbackQueryHandler, filters, ContextTypes

TOKEN = os.environ.get("BOT_TOKEN")

DEVELOPERS = [123456789]

web_app = Flask(__name__)

@web_app.route('/')
def home():
    return "Bot is running!"

def run_web():
    port = int(os.environ.get("PORT", 8080))
    web_app.run(host="0.0.0.0", port=port)

whispers = {}
games_xo = {}

QUESTIONS = [
    {"q": "ما هي عاصمة ليبيا؟", "options": ["طرابلس", "بنغازي", "مصراتة"], "ans": 0},
    {"q": "كم عدد كواكب المجموعة الشمسية؟", "options": ["7", "8", "9"], "ans": 1},
    {"q": "ما هو أسرع حيوان بري في العالم؟", "options": ["الأسد", "الفهد", "النمر"], "ans": 1},
    {"q": "ما هي أكبر قارة في العالم من حيث المساحة؟", "options": ["أفريقيا", "أوروبا", "آسيا"], "ans": 2}
]

async def menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    keyboard = [
        [InlineKeyboardButton("❓ سؤال ثقافي", callback_data="menu_quiz"),
         InlineKeyboardButton("🎮 لعبة X / O", callback_data="menu_xo")],
        [InlineKeyboardButton("🛡️ أوامر إدارة المجموعة", callback_data="menu_admin_help")]
    ]
    
    if user_id in DEVELOPERS:
        keyboard.insert(1, [InlineKeyboardButton("👑 تحكم الهمسات (للمطورين)", callback_data="menu_whisper_help")])

    reply_markup = InlineKeyboardMarkup(keyboard)
    text = "👋 **أهلاً بك في لوحة تحكم البوت!**\nاختر ما تريد تشغيله من الأزرار بالأسفل:"
    
    if update.message:
        await update.message.reply_text(text, reply_markup=reply_markup, parse_mode="Markdown")
    elif update.callback_query:
        await update.callback_query.edit_message_text(text, reply_markup=reply_markup, parse_mode="Markdown")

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

async def button_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    data = query.data
    user = query.from_user

    if data == "back_menu":
        await menu(update, context)

    elif data == "menu_whisper_help":
        if user.id not in DEVELOPERS:
            return await query.answer("⛔ هذا القسم مخصص للمطورين فقط!", show_alert=True)
            
        bot_username = context.bot.username
        keyboard = [
            [InlineKeyboardButton("✍️ إرسال همسة الآن", switch_inline_query_current_chat="@يوزر_الشخص اكتب همستك هنا")],
            [InlineKeyboardButton("🔙 رجوع للقائمة", callback_data="back_menu")]
        ]
        msg = (
            "👑 **لوحة تحكم الهمسات (للمطورين فقط):**\n\n"
            f"1. اكتب في المجموعة: `@{bot_username} @يوزر_العضو نص الهمسة`\n"
            "2. **صلاحيات المطور:** يحق للمطورين فقط إرسال الهمسات، قراءة أي همسة، أو حذفها في أي وقت."
        )
        await query.edit_message_text(msg, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="Markdown")

    elif data == "menu_admin_help":
        keyboard = [[InlineKeyboardButton("🔙 رجوع للقائمة", callback_data="back_menu")]]
        msg = (
            "🛡️ **أوامر إدارة المجموعة (للمشرفين بالرد على رسالة العضو):**\n\n"
            "• `/ban` : طرد العضو نهائياً\n"
            "• `/mute` : كتم العضو ومنعه من الكتابة\n"
            "• `/unmute` : فك الكتم عن العضو\n"
            "• `/menu` : إظهار لوحة التحكم والألعاب"
        )
        await query.edit_message_text(msg, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="Markdown")

    elif data == "menu_quiz":
        await send_quiz(query)

    elif data.startswith("ans_"):
        _, q_idx, opt_idx = data.split("_")
        q_idx, opt_idx = int(q_idx), int(opt_idx)
        correct_idx = QUESTIONS[q_idx]["ans"]
        
        if opt_idx == correct_idx:
            await query.answer("✅ إجابة صحيحة! أحسنت.", show_alert=True)
            keyboard = [[InlineKeyboardButton("➡️ سؤال آخر", callback_data="menu_quiz")],
                        [InlineKeyboardButton("🔙 القائمة", callback_data="back_menu")]]
            await query.edit_message_text(f"🎉 أجاب **{user.first_name}** إجابة صحيحة!\nالإجابة هي: **{QUESTIONS[q_idx]['options'][correct_idx]}**", reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="Markdown")
        else:
            await query.answer("❌ إجابة خاطئة! حاول مرة أخرى.", show_alert=True)

    elif data == "menu_xo":
        game_id = str(uuid.uuid4())[:6]
        games_xo[game_id] = {
            "board": [""] * 9,
            "p1": user.id,
            "p1_name": user.first_name,
            "p2": None,
            "p2_name": "الخصم",
            "turn": "❌"
        }
        await query.edit_message_text(
            f"🎮 **لعبة X / O**\nاللاعب ❌: {user.first_name}\nاللاعب ⭕: (أي عضو يضغط الآن سينضم كخصم)\n\nالدور الآن لـ: ❌",
            reply_markup=build_xo_board(game_id),
            parse_mode="Markdown"
        )

    elif data.startswith("xo_"):
        _, game_id, idx = data.split("_")
        idx = int(idx)
        game = games_xo.get(game_id)
        if not game:
            return await query.answer("انتهت هذه اللعبة.", show_alert=True)

        if game["turn"] == "❌":
            if user.id != game["p1"]:
                return await query.answer("ليس دورك الآن!", show_alert=True)
        else:
            if game["p2"] is None and user.id != game["p1"]:
                game["p2"] = user.id
                game["p2_name"] = user.first_name
            elif user.id != game["p2"]:
                return await query.answer("ليس دورك الآن!", show_alert=True)

        if game["board"][idx] != "":
            return await query.answer("هذا المربع محجوز!", show_alert=True)

        game["board"][idx] = game["turn"]
        winner = check_xo_winner(game["board"])

        if winner:
            del games_xo[game_id]
            keyboard = [[InlineKeyboardButton("🔄 لعب مرة أخرى", callback_data="menu_xo")]]
            if winner == "Draw":
                msg = f"🤝 **تعادل!** بين {game['p1_name']} و {game['p2_name']}."
            else:
                win_name = game["p1_name"] if winner == "❌" else game["p2_name"]
                msg = f"🏆 **مبروك! الفائز هو {win_name} ({winner})**"
            await query.edit_message_text(msg, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="Markdown")
        else:
            game["turn"] = "⭕" if game["turn"] == "❌" else "❌"
            await query.edit_message_text(
                f"🎮 **لعبة X / O**\n❌ {game['p1_name']} ضد ⭕ {game['p2_name']}\n\nالدور الآن لـ: {game['turn']}",
                reply_markup=build_xo_board(game_id),
                parse_mode="Markdown"
            )

    elif data.startswith("whisper_"):
        whisper_id = data.split("_")[1]
        w_data = whispers.get(whisper_id)
        if not w_data:
            return await query.answer("عذراً، هذه الهمسة محذوفة أو منتهية.", show_alert=True)

        username = (user.username or "").lower()
        if user.id in DEVELOPERS or username == w_data["target_username"]:
            await query.answer(f"🤫 الهمسة:\n{w_data['text']}", show_alert=True)
        else:
            await query.answer("🔒 هذه الهمسة ليست موجهة لك!", show_alert=True)

    elif data.startswith("delwhisper_"):
        if user.id not in DEVELOPERS:
            return await query.answer("⛔ حذف الهمسات متاح للمطورين فقط!", show_alert=True)
            
        whisper_id = data.split("_")[1]
        if whisper_id in whispers:
            del whispers[whisper_id]
        await query.edit_message_text("🗑️ *تم حذف هذه الهمسة بواسطة المطور.*", parse_mode="Markdown")

async def inline_whisper(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.inline_query.from_user.id
    
    if user_id not in DEVELOPERS:
        results = [
            InlineQueryResultArticle(
                id="not_dev",
                title="⛔ عذراً، ميزة الهمسات للمطورين فقط",
                description="لا تملك صلاحية استخدام الهمسات في هذا البوت",
                input_message_content=InputTextMessageContent("⛔ عذراً، إرسال الهمسات مقتصر على مطوري البوت فقط.")
            )
        ]
        return await update.inline_query.answer(results, cache_time=0)

    query = update.inline_query.query.strip()
    if not query or not query.startswith("@"):
        return

    parts = query.split(" ", 1)
    if len(parts) < 2:
        return

    target_username = parts[0].replace("@", "").lower()
    secret_text = parts[1]
    whisper_id = str(uuid.uuid4())[:8]

    whispers[whisper_id] = {
        "sender_id": user_id,
        "target_username": target_username,
        "text": secret_text
    }

    keyboard = [[
