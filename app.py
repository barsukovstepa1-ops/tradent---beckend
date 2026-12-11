import os
import sqlite3
import asyncio
from datetime import datetime, timedelta
from flask import Flask, request, jsonify
from telegram import Update, LabeledPrice, Bot
from telegram.ext import Application, CommandHandler, PreCheckoutQueryHandler, MessageHandler, filters, ContextTypes

# --- НАСТРОЙКИ ---
BOT_TOKEN = os.environ.get("BOT_TOKEN")
ADMIN_ID = int(os.environ.get("ADMIN_ID", "0"))
# Render сам подставит свой URL в эту переменную
RENDER_EXTERNAL_URL = os.environ.get("RENDER_EXTERNAL_URL")

# Тарифы
PRICES = {
    "trial_3": {"stars": 39, "analyses": 3, "days": 0},
    "pack_10": {"stars": 249, "analyses": 10, "days": 0},
    "pack_50": {"stars": 699, "analyses": 50, "days": 0},
    "sub_month": {"stars": 2999, "analyses": 999999, "days": 30}
}

# --- БАЗА ДАННЫХ ---
conn = sqlite3.connect('tradent.db', check_same_thread=False)
cursor = conn.cursor()
cursor.execute('''CREATE TABLE IF NOT EXISTS users 
                  (user_id INTEGER PRIMARY KEY, 
                   analyses_left INTEGER DEFAULT 0, 
                   sub_end TIMESTAMP,
                   total_spent INTEGER DEFAULT 0)''')
conn.commit()

app = Flask(__name__)
application = Application.builder().token(BOT_TOKEN).build()

# --- API ДЛЯ HTML ---
@app.route('/api/check_status')
def check_status():
    user_id = request.args.get('user_id')
    if not user_id:
        return jsonify({"analyses": 0, "sub_active": False})
    cursor.execute("SELECT analyses_left, sub_end FROM users WHERE user_id = ?", (int(user_id),))
    res = cursor.fetchone()
    if not res:
        return jsonify({"analyses": 0, "sub_active": False})
    analyses_left, sub_end = res
    sub_active = False
    if sub_end:
        try:
            if datetime.now() < datetime.fromisoformat(sub_end):
                sub_active = True
        except: pass
    return jsonify({"analyses": analyses_left, "sub_active": sub_active})

@app.route('/api/create_invoice')
def create_invoice():
    user_id = request.args.get('user_id')
    plan = request.args.get('plan')
    if not user_id or plan not in PRICES:
        return jsonify({"error": "Invalid request"}), 400
    import requests
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/createInvoiceLink"
    payload = {
        "title": f"TRADENT: {plan}", "description": "Доступ к анализу.",
        "payload": f"{user_id}|{plan}", "provider_token": "", "currency": "XTR",
        "prices": [{"label": "Доступ", "amount": PRICES[plan]["stars"]}]
    }
    r = requests.post(url, json=payload)
    data = r.json()
    if data.get("ok"): return jsonify({"link": data["result"]})
    return jsonify({"error": "Telegram error"}), 500

@app.route('/health')
def health(): return "OK"

# --- WEBHOOK ОБРАБОТЧИК ---
@app.route(f'/{BOT_TOKEN}', methods=['POST'])
def webhook():
    if request.headers.get('content-type') == 'application/json':
        update = Update.de_json(request.get_json(force=True), application.bot)
        asyncio.run(application.process_update(update))
        return 'ok'
    return 'forbidden', 403

# --- ЛОГИКА БОТА ---
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Добро пожаловать в TRADENT!")

async def stats_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if ADMIN_ID != 0 and update.effective_user.id != ADMIN_ID: return
    cursor.execute("SELECT COUNT(*), SUM(total_spent) FROM users")
    users_count, total_stars = cursor.fetchone()
    total_stars = total_stars or 0
    await update.message.reply_text(f"📊 Статистика\n👥 Пользователей: {users_count}\n💰 Stars: {total_stars}")

async def precheckout_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.pre_checkout_query.answer(ok=True)

async def successful_payment_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    payload = update.message.successful_payment.invoice_payload
    user_id_str, plan = payload.split('|')
    user_id = int(user_id_str)
    price_info = PRICES[plan]
    cursor.execute("SELECT analyses_left, sub_end FROM users WHERE user_id = ?", (user_id,))
    res = cursor.fetchone()
    new_analyses = price_info["analyses"]
    new_sub_end = None
    if res:
        if res[1]:
            try:
                current_end = datetime.fromisoformat(res[1])
                if current_end > datetime.now():
                    new_sub_end = (current_end + timedelta(days=price_info["days"])).isoformat() if price_info["days"] > 0 else res[1]
            except: pass
        if price_info["analyses"] < 999999: new_analyses = res[0] + price_info["analyses"]
        cursor.execute("UPDATE users SET analyses_left = ?, sub_end = ?, total_spent = total_spent + ? WHERE user_id = ?", (new_analyses, new_sub_end, price_info["stars"], user_id))
    else:
        if price_info["days"] > 0: new_sub_end = (datetime.now() + timedelta(days=price_info["days"])).isoformat()
        cursor.execute("INSERT INTO users (user_id, analyses_left, sub_end, total_spent) VALUES (?, ?, ?, ?)", (user_id, new_analyses, new_sub_end, price_info["stars"]))
    conn.commit()
    await update.message.reply_text("✅ Оплата прошла! Откройте терминал.")

application.add_handler(CommandHandler("start", start))
application.add_handler(CommandHandler("stats", stats_command))
application.add_handler(PreCheckoutQueryHandler(precheckout_callback))
application.add_handler(MessageHandler(filters.SUCCESSFUL_PAYMENT, successful_payment_callback))

# --- ЗАПУСК ---
if __name__ == '__main__':
    # Устанавливаем webhook при старте
    if RENDER_EXTERNAL_URL:
        webhook_url = f"{RENDER_EXTERNAL_URL}/{BOT_TOKEN}"
        asyncio.run(application.bot.set_webhook(url=webhook_url))
        print(f"Webhook set to {webhook_url}")
    
    port = int(os.environ.get('PORT', 10000))
    app.run(host='0.0.0.0', port=port)
