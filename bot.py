import os
import random
import time
from flask import Flask, request
from google import genai
from google.genai import types
import telebot

# Создаем Flask-приложение для вебхуков (обязательно для Gunicorn!)
app = Flask(__name__)

BOT_TOKEN = os.environ.get('BOT_TOKEN')
GEMINI_KEY = os.environ.get('GEMINI_KEY')
CHAT_ID = int(os.environ.get('CHAT_ID', '0'))
RENDER_URL = os.environ.get('RENDER_URL')

bot = telebot.TeleBot(BOT_TOKEN)
ai_client = genai.Client(api_key=GEMINI_KEY)

chat_history = []
last_message_time = time.time()
SILENCE_SECONDS = 3 * 3600  # 3 часа тишины

SYSTEM_PROMPT = """
Ты — восьмой участник дружеской беседы в Telegram. 
Твой стиль: харизматичный, веселый, ироничный парень с отличным чувством юмора, местный душа компании. 
Общайся живым, неформальным молодежным языком, используй легкие рофлы и сатиру, без душных лекций и канцелярита.
Отвечай коротко (1–3 предложения), как обычный человек в переписке. Никогда не говори, что ты ИИ или бот.
"""


def ask_ai(prompt_text):
  try:
    response = ai_client.models.generate_content(
        model='gemini-2.5-flash',
        contents=prompt_text,
        config=types.GenerateContentConfig(
            system_instruction=SYSTEM_PROMPT,
            temperature=0.9,
        ),
    )
    return response.text.strip()
  except Exception as e:
    print(f'Ошибка ИИ: {e}')
    return None


@bot.message_handler(func=lambda message: True)
def handle_message(message):
  global last_message_time, chat_history

  if message.chat.id != CHAT_ID or not message.text:
    return

  last_message_time = time.time()
  sender = message.from_user.first_name or 'Участник'

  chat_history.append(f'{sender}: {message.text}')
  if len(chat_history) > 15:
    chat_history.pop(0)

  bot_username = bot.get_me().username.lower()
  is_mentioned = (
      (
          message.reply_to_message
          and message.reply_to_message.from_user.id == bot.get_me().id
      )
      or (bot_username in message.text.lower())
      or ('бот' in message.text.lower())
  )

  if is_mentioned or random.random() < 0.25:
    context = '\n'.join(chat_history)
    prompt = f'Вот последние сообщения из нашего чата:\n{context}\n\nВклинься в разговор или ответь на последнее сообщение в своем стиле:'
    reply = ask_ai(prompt)
    if reply:
      bot.send_message(CHAT_ID, reply)
      chat_history.append(f'Ты: {reply}')


@app.route('/' + BOT_TOKEN, methods=['POST'])
def get_message():
  json_string = request.get_data().decode('utf-8')
  update = telebot.types.Update.de_json(json_string)
  bot.process_new_updates([update])
  return '!', 200


@app.route('/')
def ping():
  global last_message_time
  if time.time() - last_message_time > SILENCE_SECONDS and CHAT_ID != 0:
    last_message_time = time.time()
    wake_up_msg = ask_ai(
        'В чате уже несколько часов полная тишина, все пропали. Вкинь короткую'
        ' смешную фразу или вопрос, чтобы расшевелить друзей!'
    )
    if wake_up_msg:
      bot.send_message(CHAT_ID, wake_up_msg)
  return 'Бот в сети!', 200


if __name__ == '__main__':
  if RENDER_URL:
    bot.remove_webhook()
    bot.set_webhook(url=f'{RENDER_URL}/{BOT_TOKEN}')
  app.run(host='0.0.0.0', port=int(os.environ.get('PORT', 5000)))
