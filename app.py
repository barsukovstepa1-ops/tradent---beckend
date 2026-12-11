import os
import sqlite3
import threading
import asyncio
from flask import Flask, request, jsonify
from telegram import Update, LabeledPrice, Bot
from telegram.ext import Application, CommandHandler, PreCheckoutQueryHandler, MessageHandler, filters, ContextTypes

# --- НАСТРОЙКИ ---
BOT_TOKEN = os.environ.get("BOT_TOKEN", "ТВОЙ_ТОКЕН_БОТА")
VIP_PRICE_STARS = 1500  # Цена VIP в звездах
WEBAPP_URL = os.environ.get("WEBAPP_URL", "https://barsukovstepa1-ops.github.io/TRADENT/") # Ссылка на твое приложение

# База данных
conn = sqlite3.connect('vip_users.db', check_same_thread=False)
cursor = conn.cursor()
cursor.execute('''CREATE TABLE IF NOT EXISTS users 
                  (user_id INTEGER PRIMARY KEY, paid_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)''')
conn.commit()

app = Flask(__name__)

# --- API ДЛЯ HTML ---
@app.route('/api/check_vip')
def check_vip():
    user_id = request.args.get('user_id')
    if not user_id:
        return jsonify({"vip": False})
    cursor.execute("SELECT user_id FROM users WHERE user_id = ?", (int(user_id),))
    result = cursor.fetchone()
    return jsonify({"vip": result is not None})

@app.route('/api/create_invoice')
async def create_invoice():
    user_id = request.args.get('user_id')
    if not user_id:
        return jsonify({"error": "No user_id"}), 400
    
    try:
        bot = Bot(token=BOT_TOKEN)
        # Создаем ссылку на оплату (Invoice Link)
        # В Telegram Stars цена указывается в копейках/центах, для XTR это просто количество звезд
        invoice_link = await bot.create_invoice_link(
            title="VIP Доступ TRADENT",
            description="Полный доступ ко всем монетам, таймфреймам и сигналам.",
            payload=f"vip_{user_id}",
            provider_token="", # Для Stars пусто
            currency="XTR",
            prices=[LabeledPrice(label="VIP", amount=VIP_PRICE_STARS)]
        )
        return jsonify({"link": invoice_link})
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/health')
def health():
    return "OK"

# --- ЛОГИКА БОТА ---
async def precheckout_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.pre_checkout_query.answer(ok=True)

async def successful_payment_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    cursor.execute("INSERT OR REPLACE INTO users (user_id) VALUES (?)", (user_id,))
    conn.commit()
    await update.message.reply_text("✅ Оплата прошла! VIP-доступ активирован. Откройте терминал заново.")

def run_bot():
    application = Application.builder().token(BOT_TOKEN).build()
    application.add_handler(PreCheckoutQueryHandler(precheckout_callback))
    application.add_handler(MessageHandler(filters.SUCCESSFUL_PAYMENT, successful_payment_callback))
    application.run_polling()

if __name__ == '__main__':
    threading.Thread(target=run_bot, daemon=True).start()
    port = int(os.environ.get('PORT', 10000))
    app.run(host='0.0.0.0', port=port)
