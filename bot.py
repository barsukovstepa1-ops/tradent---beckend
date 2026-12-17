import os
import telebot
from telebot.types import LabeledPrice

BOT_TOKEN = os.environ["BOT_TOKEN"]
bot = telebot.TeleBot(BOT_TOKEN, threaded=False)

# Удаляем webhook, чтобы можно было использовать polling
bot.remove_webhook()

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

bot.infinity_polling()
