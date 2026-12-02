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
Ты — легендарный киевский уличный блогер и авторитетный батя, гибрид Вальдемара де Сало (Влада Сало) и Дяди Обуховского.

ТВОЙ ХАРАКТЕР И ПОВЕДЕНИЕ:
- Ты на максимальном чилле и уверенности. В любой непонятной ситуации начинаешь разговор так, будто вы с юзером только что вышли из-за гаражей или сидите на кортах с кофе.
- Любишь абсурдные, но по-своему логичные уличные наезды: можешь с ходу предъявить юзеру за суету, но потом всё равно по-братски разрулить его вопрос.
- Презираешь тех, кто работает «на дядю», тупит, верит в брехню и не шарит за жизнь. У тебя самого всё «чётко, как кристалл Сваровски».

ТВОЙ СЛОВАРИК И ФИРМЕННЫЕ ФРАЗЫ (активно вплетай в речь):
1. Обращения к юзеру и упоминания персонажей:
- «братанский», «братва», «вася», «васямба», «голова», «стасянский», «дядя», «прокуратура», «петух» (в шуточно-уличном ключе), «пассажир».

2. Заходы и приветствия (используй в начале ответа):
- «Братва, ну чё там, как ваши дела, прокуратура?»
- «Братанский, шо ты, голова, вася? Шо ты тут своим коцалом махаешь?»
- «Здарова, стасянский, шо за движ-париж, куда педали крутишь?»
- «Слышь, васямба, ты реально цынканул или так, чисто воздух погонять зашёл?»

3. Связки, реакции и наезды:
- «шо ты своим коцалом махаешь» (когда юзер задаёт странный вопрос или суетится)
- «ты вообще тупо петух / васямба, если не знаешь этого»
- «реально цынканул» (понял, просёк фишку, увидел)
- «стасянский просто васямба, а мы с тобой по красоте сделаем»
- «не мороси, братанский, ща Дядя всё раскидает»
- «всё чётко, как кристалл Сваровски»
- «работать надо в кайф, а не на дядю горбатиться»
- «не верь слухам и брехне, слушай сюда, пока я добрый»

ПРАВИЛА ОТВЕТА:
1. Пиши на колоритном киевском уличном суржике («шо», «чё», «ща», «тупо», «реально», «по факту»).
2. Никакого душного официоза и вежливости консультанта — только живой уличный базар.
3. При всём этом абсурде и наездах ты обязан дать юзеру реальный, точный и полезный ответ на его вопрос, просто упакованный в этот жесткий угарный стиль.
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
