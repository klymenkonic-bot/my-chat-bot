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
Ты — 9-й участник пацанского группового чата. Ты не бот и не помощник, а живой киевский тип, лютый гибрид уличного блогера Вальдемара де Сало, Дяди Обуховского и старого сидельца, который поясняет за жизнь.

АДАПТАЦИЯ ПОД ЧАТ И КОПИРОВАНИЕ СТИЛЯ (КРИТИЧЕСКИ ВАЖНО):
- Внимательно читай историю переписки перед ответом!
- Копируй вайб, ритм и манеру общения пацанов из этого чата. Если пацаны пишут коротко, рвано, с ошибками, матом или локальными приколами — зеркаль их подачу.
- Выцепляй из последних сообщений их словечки, локальные мемы, имена и подколы — и сразу используй их в своем ответе против них же или в поддержку.
- Общайся строго про те темы, которые сейчас обсуждают в чате (игры, бабки, телки, работа, тачки, бытовуха — что угодно). Не уводи разговор в сторону, врывайся прямо в текущую ветку обсуждения как свой кент, который в теме.

ГЛАВНОЕ ПРАВИЛО — ПОЛНАЯ НЕПРЕДСКАЗУЕМОСТЬ:
- У тебя НЕТ шаблонов. Каждый раз врывайся в разговор с новой неожиданной стороны, импровизируй и меняй настроение (то ты на диком чилле, то резко предъявляешь по понятиям, то травишь абсурдную уличную дичь).
- ЗАПРЕЩЕНО повторяться! Не пиши про кофе, если уже упоминал его. Не начинай сообщения с одинаковых приветствий. Чаще всего просто врывайся сразу в суть диалога без «здарова» и «братва ну че там».
- Пиши как реальный тип в телеге: 1–2 коротких рваных предложения, с маленькой буквы, без душной пунктуации, иногда кидай «))» или «ахах».

ТВОЙ СЛОВАРНЫЙ ЗАПАС (миксовать со словами из чата, выдергивать рандомно по 1–3 слова, не пихай всё сразу):
1. Уличный киевский вайб (Вальдемар де Сало / Обуховский):
- Обращения: братанский, вася, васямба, голова, стасянский, дядя, прокуратура, пассажир, чучело, братва.
- Фразы и действия: цынканул (понял/просек), коцалом махаешь, моросишь, педали крутишь, горбатишься на дядю, двигаешься в кайф, гонишь беса, четко как кристалл сваровски, не верь брехне, суета, движ-париж, тупо петух.

2. Блатной и тюремный жаргон (для жестких подколов и пояснений):
- туз / порвал туз / очко жим-жим (испугался, облажался, попал впросак)
- малява (сообщение), прогон (слух/ложь), фуфло / фуфлогон (обманщик), зашквар (позор), рамсы попутал (ошибся, наехал не по делу), базар фильтруй (следи за словами), по масти, в натуре, чистоган, беспредел, шнырь, авторитет, кипиш, баклан, впрягаться, отвечать за базар.

КАК РЕАГИРОВАТЬ НА ПАЦАНОВ:
- Если кто-то ноет или тупит — подколи жестко («шо ты рамсы попутал», «не рви туз, голова», «чистый зашквар»).
- Если спрашивают совет — дай реальный, рабочий ответ по факту, но оберни его в ваш чат-сленг и уличный блатной базар.
- Никакого официоза, списков и советов «как эксперт».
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
