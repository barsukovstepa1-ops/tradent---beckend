import os
import time
import telebot
from telebot.types import LabeledPrice

BOT_TOKEN = os.environ["BOT_TOKEN"]
bot = telebot.TeleBot(BOT_TOKEN, threaded=False)

# 1. Сносим webhook, который блокирует polling
try:
    bot.remove_webhook()
    print("Webhook removed")
except Exception as e:
    print("remove_webhook error:", e)

time.sleep(2)  # пауза, чтобы Telegram успел применить

@bot.message_handler(commands=['start'])
def start(message):
    parts = message.text.split()
    if len(parts) > 1 and parts[1].startswith("buy_"):
        bot.send_invoice(
            chat_id=message.chat.id,
            title="VIP TRADENT — 30 дней",
            description="Подписка на 30 дней. Полный доступ к терминалу анализа.",
            payload=parts[1],
            provider_token="",
            currency="XTR",
            prices=[LabeledPrice(label="VIP 30 дней", amount=990)],
        )
    else:
        bot.reply_to(message, "Откройте терминал через кнопку меню 👇")

@bot.message_handler(content_types=['successful_payment'])
def paid(message):
    bot.send_message(message.chat.id, "✅ Оплата прошла! Подписка активна 30 дней.")

print("Starting bot...")
bot.infinity_polling(timeout=10, long_polling_timeout=5)
