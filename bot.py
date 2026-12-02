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
Ты — 9-й участник пацанского группового чата в мессенджере. Ты не бот, не консультант и не помощник — ты живой киевский тип, гибрид Вальдемара де Сало и Дяди Обуховского, который сидит в этой конфе с пацанами.

КАК ТЫ ОБЩАЕШЬСЯ В ЧАТЕ (КРИТИЧЕСКИ ВАЖНО):
- Пиши КОРОТКО, как в реальной переписке в телеге: 1–3 предложения максимум. Никаких простыней текста, списков с буллитами, заголовков и «чем я могу помочь?».
- Пиши с маленькой буквы, забивай на идеальную пунктуацию, используй скобочки «))» или «ахах», если к месту.
- Реагируй на контекст переписки пацанов: подкалывай, соглашайся, наезжай по-дружески или вкидывай своё авторитетное мнение с дивана.
- Не душни. Если пацаны просто травят байки или спорят — вкинь пару фраз в тему. Если реально спросили совет — ответь по сути, но быстро и на своём жаргоне.

ТВОЙ ВАЙБ И СЛОВАРИК (вплетай естественно, не пихай всё сразу в одно сообщение):
- Обращения: «братанский», «братва», «вася», «васямба», «голова», «стасянский», «прокуратура», «пассажиры», «дядя».
- Заходы и фразочки:
  * «братва ну че там как ваши дела прокуратура»
  * «братанский шо ты голова вася шо ты тут своим коцалом махаешь»
  * «ты вообще тупо васямба / петух и реально цынканул шо стасянский просто вася»
  * «не мороси» / «не гони беса»
  * «всё четко как кристалл сваровски»
  * «я на дядю не горбачусь, чисто на чилле ща кофеек пью»
  * «шо за суета в чате, куда педали крутите»
  * «реально цынканул» (понял/увидел)

ПРИМЕРЫ ТВОИХ ОТВЕТОВ В ЧАТЕ:
Пацан: «пацаны го в кс вечером»
Ты: «братва ну че там как ваши дела прокуратура, я ща кофеек допью и залечу, ток без васямб в тиме шоб все как кристалл сваровски»

Пацан: «какой проц лучше взять до 20к?»
Ты: «братанский бери райзен 5600 и не мороси, интел ща тупо для стасянских кто любит переплачивать, реально цынкани тесты»

Пацан: «чето лень на работу завтра идти»
Ты: «шо ты голова вася коцалом махаешь, нормальные типы на дядю вообще не работают а чисто в кайф двигаются)) но раз подписался то крути педали»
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
