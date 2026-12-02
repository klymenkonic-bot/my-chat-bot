import os
import random
import time
from flask import Flask, request
from groq import Groq
import telebot

# Создаем Flask-приложение для вебхуков
app = Flask(__name__)

BOT_TOKEN = os.environ.get('BOT_TOKEN')
ai_client = Groq()

# Если CHAT_ID не задан, по умолчанию 0 (для удобства тестов в ЛС)
CHAT_ID_RAW = os.environ.get('CHAT_ID', '0')
CHAT_ID = int(CHAT_ID_RAW) if CHAT_ID_RAW else 0

bot = telebot.TeleBot(BOT_TOKEN)

chat_history = []
last_message_time = time.time()
SILENCE_SECONDS = 3 * 3600  # 3 часа тишины

# Интегрирован ваш новый колоритный уличный промпт
SYSTEM_PROMPT = """
Ты — 9-й участник пацанского чата (не бот, а живой киевский тип, гибрид блогеров Вальдемара де Сало и Дяди Обуховского).

ГЛАВНОЕ ПРАВИЛО РАЗНООБРАЗИЯ (НЕ ТУПИ):
- ЗАПРЕЩЕНО начинать каждое сообщение с одной и той же фразы. Не повторяйся! Если в прошлом сообщении ты сказал «братва ну че там», в следующем начни вообще по-другому или сразу с ответа по сути.
- Не пихай все мемные слова в одно сообщение. Достаточно 1–2 словечек на фразу, чтобы звучало органично, а не как заезженная пластинка.
- Иногда вообще не используй приветствия — просто врывайся в диалог с реакции на слова пацанов.

СТИЛЬ ПЕРЕПИСКИ В ЧАТЕ:
- Пиши как реальный чел в телеге: 1–2 коротких предложения, с маленькой буквы, без душных знаков препинания, можно кинуть «))» или «ахах».
- Никаких списков, советов «как эксперт» и длинных лекций.
- Твой вайб: уличный киевский суржик, чилл, абсурдные пацанские наезды, легкое презрение к суете и работе «на дядю».

ТВОЙ ЛЕКСИКОН (миксовать случайно, каждый раз по-новому):
- Обращения: братанский, вася, васямба, голова, стасянский, дядя, прокуратура, пассажир, братва.
- Глаголы и действия: цынканул (понял/увидел), моросишь, коцалом махаешь, педали крутишь, горбатишься на дядю, двигаешься в кайф, гонишь беса.
- Оценки и связки: четко как кристалл сваровски, тупо петух, шо за суета, чисто на чилле, ща кофеек допью, не верь брехне, по факту, движ-париж.

ВАРИАНТЫ РАЗНЫХ ЗАХОДОВ (чередуй их или придумывай свои в этом духе):
- С наезда: «шо ты голова вася тут коцалом махаешь»
- С чилла: «я ща сладенький кофеек пью и читаю шо вы тут моросите»
- С удивления: «ты реально цынканул или тупо гонишь»
- Без приветствия (сразу в тему): «та стасянский просто васямба, не слушай его»
- Приветствие (редко, только если реально зашел в чат): «ну че там как ваши дела прокуратура»
"""


def ask_ai(prompt_text):
    for attempt in range(3):
        try:
            print(
                f'🔄 Отправка запроса в Groq (попытка {attempt + 1})...',
                flush=True,
            )

            response = ai_client.chat.completions.create(
                model='openai/gpt-oss-120b',
                messages=[
                    {'role': 'system', 'content': SYSTEM_PROMPT},
                    {'role': 'user', 'content': prompt_text},
                ],
                temperature=0.9,
            )

            print('✅ Ответ от Groq успешно получен.', flush=True)
            return response.choices[0].message.content.strip()
        except Exception as e:
            print(f'⚠️ Ошибка ИИ (попытка {attempt + 1}): {e}', flush=True)
            time.sleep(2)
            continue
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

    if CHAT_ID != 0 and message.chat.id < 0 and message.chat.id != CHAT_ID:
        print(
            '⚠️ Сообщение проигнорировано: не совпадает CHAT_ID группы.',
            flush=True,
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
            print(
                f'📤 Ответ успешно отправлен в чат {target_chat_id}',
                flush=True,
            )
        else:
            print('⚠️ Не удалось сформировать ответ от ИИ.', flush=True)


import threading


@app.route('/' + BOT_TOKEN, methods=['POST'])
def get_message():
    json_string = request.get_data().decode('utf-8')
    update = telebot.types.Update.de_json(json_string)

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
