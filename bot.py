import os
import random
import time
from flask import Flask, request
from google import genai
from google.genai import types
import telebot

# Создаем Flask-приложение для вебхуков
app = Flask(__name__)

BOT_TOKEN = os.environ.get('BOT_TOKEN')
# Клиент автоматически подтягивает GEMINI_API_KEY из переменных окружения Render
ai_client = genai.Client()

# Если CHAT_ID не задан, по умолчанию 0 (для удобства тестов в ЛС)
CHAT_ID_RAW = os.environ.get('CHAT_ID', '0')
CHAT_ID = int(CHAT_ID_RAW) if CHAT_ID_RAW else 0

bot = telebot.TeleBot(BOT_TOKEN)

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
  # Делаем до 3 попыток на случай временных перегрузок сервера Google (ошибка 503)
  for attempt in range(3):
    try:
      print(f'🔄 Отправка запроса в Gemini (попытка {attempt + 1})...', flush=True)
      
      response = ai_client.models.generate_content(
          model='gemini-3.8-flash',
          contents=prompt_text,
          config=types.GenerateContentConfig(
              system_instruction=SYSTEM_PROMPT,
              temperature=0.9,
          ),
      )
      
      print('✅ Ответ от Gemini успешно получен.', flush=True)
      return response.text.strip()
    except Exception as e:
      print(f'⚠️ Ошибка ИИ (попытка {attempt + 1}): {e}', flush=True)
      if '503' in str(e) or 'UNAVAILABLE' in str(e):
        time.sleep(2)
        continue
      break
  return None


@bot.message_handler(func=lambda message: True)
def handle_message(message):
  global last_message_time, chat_history

  print(
      f'📩 Получено сообщение от "{message.from_user.first_name}"'
      f' (ID: {message.chat.id}): {message.text}',
      flush=True,
  )

  if not message.text:
    return

  # Если CHAT_ID задан, в групповых чатах проверяем его, но в ЛС (chat.id > 0) отвечаем всегда
  if CHAT_ID != 0 and message.chat.id < 0 and message.chat.id != CHAT_ID:
    print(
        '⚠️ Сообщение проигнорировано: не совпадает CHAT_ID группы.', flush=True
    )
    return

  last_message_time = time.time()
  sender = message.from_user.first_name or 'Участник'

  chat_history.append(f'{sender}: {message.text}')
  if len(chat_history) > 15:
    chat_history.pop(0)

  target_chat_id = message.chat.id

  try:
    bot_username = bot.get_me().username.lower()
  except Exception:
    bot_username = ''

  # Условия ответа: личные сообщения, упоминание по имени/слову "бот" или случайный шанс 25%
  is_mentioned = (
      message.chat.id > 0
      or (
          message.reply_to_message
          and message.reply_to_message.from_user.id == bot.get_me().id
      )
      or (bot_username and bot_username in message.text.lower())
      or ('бот' in message.text.lower())
  )

  if is_mentioned or random.random() < 0.25:
    context = '\n'.join(chat_history)
    prompt = f'Вот последние сообщения из нашего чата:\n{context}\n\nВклинься в разговор или ответь на последнее сообщение в своем стиле:'
    reply = ask_ai(prompt)
    if reply:
      bot.send_message(target_chat_id, reply)
      chat_history.append(f'Ты: {reply}')
      print(f'📤 Ответ успешно отправлен в чат {target_chat_id}', flush=True)
    else:
      print('⚠️ Не удалось сформировать ответ от ИИ.', flush=True)


import threading


# Изменяем обработчик вебхука, чтобы он отвечал Telegram мгновенно
@app.route('/' + BOT_TOKEN, methods=['POST'])
def get_message():
  json_string = request.get_data().decode('utf-8')
  update = telebot.types.Update.de_json(json_string)

  # Запускаем обработку сообщения в фоновом потоке,
  # чтобы Flask мгновенно вернул Telegram код 200 и не блокировал очередь
  t = threading.Thread(target=bot.process_new_updates, args=([update],))
  t.start()

  return '!', 200


@app.route('/')
def ping():
  return 'Бот в сети!', 200


if __name__ == '__main__':
  app.run(
      host='0.0.0.0',
      port=int(os.environ.get('PORT', 10000)),
      threaded=True,
  )
