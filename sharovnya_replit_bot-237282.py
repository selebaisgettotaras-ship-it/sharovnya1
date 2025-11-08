"""
sharovnya_replit_bot.py
Telegram-бот + адмінка для більярдного клубу "Шаровня" з повним бронюванням та повідомленнями адміну.
"""

import os, json, threading, logging
from flask import Flask, render_template_string, request, redirect, session
from telegram import Bot, ReplyKeyboardMarkup, Update
from telegram.ext import Updater, CommandHandler, MessageHandler, Filters, ConversationHandler, CallbackContext

# --------------------------- CONFIG ---------------------------
BOT_TOKEN = "8509146631:AAHYIbWG64_U3FZDMKjnwOOgkNWLCo3A0ag"  # <- встав свій токен тут
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "admin123")
ADMIN_CHAT_ID = "2105521386"  # <- встав свій Telegram chat_id, куди приходять повідомлення про броні
DATA_FILE = "data.json"
HOST = "0.0.0.0"
PORT = int(os.getenv("PORT", 5000))
logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO)

# --------------------------- STATES ---------------------------
(NAME, PHONE, TABLE, TIME) = range(4)
TABLES = ["Dinaris1", "Dinaris2", "Dinaris3", "pool1", "pool2", "VIP"]

# --------------------------- Default data ---------------------------
DEFAULT_DATA = {
    "place_name": "Більярдний клуб Шаровня",
    "contacts": {
        "address": "м.Дрогобич, Гончарьска 11",
        "phone": "0988894040",
        "instagram": "https://www.instagram.com/sharovnja_drohobych"
    },
    "menu": [],
    "bar": [],
    "promos": [],
    "bookings": []
}

# --------------------------- Data helpers ---------------------------
def load_data():
    if os.path.exists(DATA_FILE):
        try:
            with open(DATA_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except:
            pass
    return DEFAULT_DATA.copy()

def save_data(data):
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

data = load_data()

# --------------------------- Flask Admin ---------------------------
app = Flask(__name__)
app.secret_key = os.getenv("FLASK_SECRET", "change-this-secret")

INDEX_HTML = """<!doctype html><html><head><meta charset="utf-8"><title>{{place}}</title></head>
<body>
<h1>{{place}}</h1>
<p><strong>Адреса:</strong> {{contacts.address}}<br>
<strong>Телефон:</strong> {{contacts.phone}}<br>
<strong>Instagram:</strong> <a href="{{contacts.instagram}}" target="_blank">{{contacts.instagram}}</a>
</p>
<h2>Меню</h2><ul>{% for it in menu %}<li>{{it.name}} — {{it.price}} грн — {{it.desc}}</li>{% else %}<li>Пуста</li>{% endfor %}</ul>
<h2>Бар</h2><ul>{% for it in bar %}<li>{{it.name}} — {{it.price}} грн — {{it.desc}}</li>{% else %}<li>Пуста</li>{% endfor %}</ul>
<h2>Акції</h2><ul>{% for p in promos %}<li>{{p.title}} — {{p.discount}}% — {{p.desc}}</li>{% else %}<li>Поки що немає</li>{% endfor %}</ul>
<p><a href="/admin">Адмінка</a></p></body></html>
"""

ADMIN_HTML = """<!doctype html><html><head><meta charset="utf-8"><title>Admin - {{place}}</title></head><body>
<h1>Admin — {{place}}</h1>
{% if not authed %}
<form method="post" action="/admin/login">
<label>Пароль: <input type="password" name="password"></label>
<button type="submit">Увійти</button>
</form>
{% else %}
<p><a href="/">Головна</a> | <a href="/admin/logout">Вийти</a></p>
<h2>Контакти</h2>
<form method="post" action="/admin/contacts">
Адреса: <input name="address" value="{{contacts.address}}"><br>
Телефон: <input name="phone" value="{{contacts.phone}}"><br>
Instagram: <input name="instagram" value="{{contacts.instagram}}"><br>
<button type="submit">Зберегти</button>
</form>
<h2>Меню</h2>
<form method="post" action="/admin/menu/add">Назва: <input name="name"> Опис: <input name="desc"> Ціна: <input name="price"> Категорія: <input name="category" value="food"><button type="submit">Додати страву</button></form>
<ul>{% for it in menu %}<li>{{it.name}} — {{it.price}} грн — {{it.desc}} <a href="/admin/menu/delete/{{it.id}}">[видалити]</a></li>{% endfor %}</ul>
<h2>Бар</h2>
<form method="post" action="/admin/bar/add">Назва: <input name="name"> Опис: <input name="desc"> Ціна: <input name="price"><button type="submit">Додати напій</button></form>
<ul>{% for it in bar %}<li>{{it.name}} — {{it.price}} грн — {{it.desc}} <a href="/admin/bar/delete/{{it.id}}">[видалити]</a></li>{% endfor %}</ul>
<h2>Акції</h2>
<form method="post" action="/admin/promo/add">Заголовок: <input name="title"> Опис: <input name="desc"> Знижка(%): <input name="discount"><button type="submit">Додати акцію</button></form>
<ul>{% for p in promos %}<li>{{p.title}} — {{p.discount}}% — {{p.desc}} <a href="/admin/promo/delete/{{p.id}}">[видалити]</a></li>{% endfor %}</ul>
<h2>Броні</h2>
<ul>{% for b in bookings %}<li>{{b.name}} — {{b.phone}} — {{b.table}} — {{b.time}} <a href="/admin/bookings/delete/{{b.id}}">[видалити]</a></li>{% else %}<li>Немає броней</li>{% endfor %}</ul>
{% endif %}</body></html>
"""

@app.route("/")
def index(): 
    return render_template_string(INDEX_HTML, place=data["place_name"], contacts=data["contacts"], menu=data["menu"], bar=data["bar"], promos=data["promos"])

@app.route("/admin", methods=["GET"])
def admin(): 
    return render_template_string(ADMIN_HTML, place=data["place_name"], contacts=data["contacts"], menu=data["menu"], bar=data["bar"], promos=data["promos"], bookings=data["bookings"], authed=session.get("admin_authed", False))

@app.route("/admin/login", methods=["POST"])
def admin_login():
    pw = request.form.get("password","")
    if pw == ADMIN_PASSWORD: session["admin_authed"] = True
    return redirect("/admin")

@app.route("/admin/logout")
def admin_logout():
    session["admin_authed"] = False
    return redirect("/admin")

# --------------------------- Telegram Bot ---------------------------
def start(update: Update, context: CallbackContext):
    kb = ReplyKeyboardMarkup([
        ["Меню страв","Бар напоїв"],
        ["Знижки","Забронювати стіл"],
        ["Контакти клубу"]
    ], resize_keyboard=True)
    update.message.reply_text(f"Вітаю у {data['place_name']}! Обери опцію.", reply_markup=kb)

def menu_cmd(update: Update, context: CallbackContext):
    if not data["menu"]: update.message.reply_text("Меню поки що порожнє."); return
    for it in data["menu"]: update.message.reply_text(f"{it['name']} — {it['price']} грн\n{it['desc']}")

def bar_cmd(update: Update, context: CallbackContext):
    if not data["bar"]: update.message.reply_text("Бар поки що порожній."); return
    for it in data["bar"]: update.message.reply_text(f"{it['name']} — {it['price']} грн\n{it['desc']}")

def promos_cmd(update: Update, context: CallbackContext):
    if not data["promos"]: update.message.reply_text("Акцій поки що немає."); return
    for p in data["promos"]: update.message.reply_text(f"{p['title']} — {p['discount']}%\n{p['desc']}")

def contacts_cmd(update: Update, context: CallbackContext):
    c = data["contacts"]
    update.message.reply_text(f"Адреса: {c['address']}\nТелефон: {c['phone']}\nInstagram: {c['instagram']}", reply_markup=ReplyKeyboardMarkup([["🔙 Меню"]], resize_keyboard=True))

# --------------------------- Booking ---------------------------
def booking_start(update: Update, context: CallbackContext):
    booked_tables = [b["table"] for b in data["bookings"]]
    available = [t for t in TABLES if t not in booked_tables]
    if not available:
        update.message.reply_text("На жаль, всі столи заброньовані на цей час.", reply_markup=ReplyKeyboardMarkup([["🔙 Меню"]], resize_keyboard=True))
        return ConversationHandler.END
    context.user_data["available_tables"] = available
    update.message.reply_text(f"Доступні столи: {', '.join(available)}\nВведи своє ім'я:")
    return NAME

def booking_name(update: Update, context: CallbackContext):
    context.user_data["name"] = update.message.text
    update.message.reply_text("Введи телефон:")
    return PHONE

def booking_phone(update: Update, context: CallbackContext):
    context.user_data["phone"] = update.message.text
    update.message.reply_text(f"Вибери стіл: {', '.join(context.user_data['available_tables'])}")
    return TABLE

def booking_table(update: Update, context: CallbackContext):
    table = update.message.text
    if table not in context.user_data["available_tables"]:
        update.message.reply_text("Невірний стіл, обери ще раз.")
        return TABLE
    context.user_data["table"] = table
    update.message.reply_text("Введи час бронювання (наприклад 18:30):")
    return TIME

def booking_time(update: Update, context: CallbackContext):
    context.user_data["time"] = update.message.text
    booking = {
        "name": context.user_data["name"],
        "phone": context.user_data["phone"],
        "table": context.user_data["table"],
        "time": context.user_data["time"]
    }
    data["bookings"].append(booking)
    save_data(data)
    update.message.reply_text(f"Дякуємо! Стол {booking['table']} заброньований на {booking['time']}.", reply_markup=ReplyKeyboardMarkup([["🔙 Меню"]], resize_keyboard=True))
    
    # Надсилаємо адміну повідомлення в ADMIN_CHAT_ID
    context.bot.send_message(chat_id=ADMIN_CHAT_ID, text=f"Нова бронь:\nІм'я: {booking['name']}\nТелефон: {booking['phone']}\nСтол: {booking['table']}\nЧас: {booking['time']}")
    
    return ConversationHandler.END

def cancel_booking(update: Update, context: CallbackContext):
    update.message.reply_text("Бронювання скасовано.", reply_markup=ReplyKeyboardMarkup([["🔙 Меню"]], resize_keyboard=True))
    return ConversationHandler.END

# --------------------------- Run Bot ---------------------------
def run_telegram_bot():
    if BOT_TOKEN=="ТВОЙ_ТОКЕН_ТУТ": logger.error("Встав токен бота!"); return
    updater=Updater(BOT_TOKEN, use_context=True); dp=updater.dispatcher
    dp.add_handler(CommandHandler("start", start))
    dp.add_handler(MessageHandler(Filters.text & ~Filters.command, lambda u,c: {
        "Меню страв": menu_cmd,
        "Бар напоїв": bar_cmd,
        "Знижки": promos_cmd,
        "Забронювати стіл": lambda u,c: booking_start(u,c),
        "Контакти клубу": contacts_cmd,
        "🔙 Меню": start
    }.get(u.message.text, lambda u,c: u.message.reply_text("Не зрозуміло, обери кнопку."))(u,c)))
    conv_handler = ConversationHandler(
        entry_points=[MessageHandler(Filters.text & ~Filters.command, booking_start)],
        states={
            NAME: [MessageHandler(Filters.text & ~Filters.command, booking_name)],
            PHONE: [MessageHandler(Filters.text & ~Filters.command, booking_phone)],
            TABLE: [MessageHandler(Filters.text & ~Filters.command, booking_table)],
            TIME: [MessageHandler(Filters.text & ~Filters.command, booking_time)]
        },
        fallbacks=[CommandHandler('cancel', cancel_booking)]
    )
    updater.dispatcher.add_handler(conv_handler)
    updater.start_polling()
    logger.info("Telegram bot started (polling).")
    updater.idle()

def start_bot_in_thread():
    t=threading.Thread(target=run_telegram_bot, daemon=True); t.start(); return t

if __name__=="__main__":
    if not os.path.exists(DATA_FILE): save_data(DEFAULT_DATA)
    start_bot_in_thread()
    try:
        from waitress import serve
        serve(app, host=HOST, port=PORT)
    except: app.run(host=HOST, port=PORT)