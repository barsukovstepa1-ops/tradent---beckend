import os
import telebot
from flask import Flask, request, jsonify
from telebot.types import LabeledPrice

BOT_TOKEN = os.environ["BOT_TOKEN"]
bot = telebot.TeleBot(BOT_TOKEN, threaded=False)
app = Flask(__name__)

# Mini App просит ссылку на оплату
@app.route('/create-invoice', methods=['POST'])
def create_invoice():
    data = request.get_json(silent=True) or {}
    user_id = data.get('userId')
    if not user_id:
        return jsonify(error='no userId'), 400
    try:
        link = bot.create_invoice_link(
            title="VIP TRADENT — 30 дней",
            description="Подписка на 30 дней. Полный доступ к терминалу анализа.",
            payload=f"vip30_{user_id}",
            provider_token="",
            currency="XTR",
            prices=[LabeledPrice(label="VIP 30 дней", amount=990)],
        )
        return jsonify(invoiceLink=link)
    except Exception as e:
        return jsonify(error=str(e)), 500

# Health-check / корень
@app.route('/', methods=['GET'])
def home():
    return "TRADENT bot is alive"

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 10000))
    app.run(host='0.0.0.0', port=port)
