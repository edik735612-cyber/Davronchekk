"""
Davronchik Shop — Telegram-бот (@davroncekk)

Что умеет:
  /start, /stars  — подсказка про кнопку мини-приложения внизу чата
  /cart           — корзина прямо в чате (удалить, очистить, оформить)
  @davroncekk 100g — inline-режим: в любом чате показывает карточки товаров
                     (название, цена, кнопка «В корзину» / «Заказать»)

Установка:
  pip install "python-telegram-bot>=21,<22"

Запуск:
  export BOT_TOKEN="123:ABC..."                       # токен от @BotFather
  export WEBAPP_URL="https://ваш-сайт/davronchik-shop.html"   # https обязателен
  export ASSETS_URL="https://ваш-сайт/thumbs"         # папка thumbs/ рядом с сайтом (иконки в inline)
  export ADMIN_ID="123456789"                         # ваш Telegram ID — сюда придут заказы
  python bot.py

В @BotFather обязательно: /setinline -> выбрать бота -> текст-подсказка, например «100g».
"""
from __future__ import annotations

import json
import logging
import os
import re
import threading
from html import escape

from telegram import (
    InlineKeyboardButton, InlineKeyboardMarkup, InlineQueryResultArticle,
    InputTextMessageContent, MenuButtonWebApp, Update, WebAppInfo,
)
from telegram.constants import ParseMode
from telegram.ext import (
    Application, CallbackQueryHandler, CommandHandler, ContextTypes,
    InlineQueryHandler, MessageHandler, filters,
)

BOT_TOKEN = os.environ.get("BOT_TOKEN", "")
WEBAPP_URL = os.environ.get("WEBAPP_URL", "")
ASSETS_URL = os.environ.get("ASSETS_URL", "").rstrip("/")
ADMIN_ID = int(os.environ.get("ADMIN_ID", "0") or 0)
CARTS_FILE = os.environ.get("CARTS_FILE", "carts.json")

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("davron")

# ───────────────────────── Каталог (взят из davronchik-shop.html) ─────────────────────────
# (id, название, цена в сумах, игра)
CATALOG = [
    ('s100', '100 Gold', 12000, 'standoff'),
    ('s200', '200 Gold', 24000, 'standoff'),
    ('s500', '500 Gold', 60000, 'standoff'),
    ('s1000', '1000 Gold', 120000, 'standoff'),
    ('s3000', '3000 Gold', 360000, 'standoff'),
    ('s5000', '5000 Gold', 600000, 'standoff'),
    ('s10000', '10000 Gold', 1150000, 'standoff'),
    ('ff100', '100+10 Алмазы', 15000, 'freefire'),
    ('ff310', '310+31 Алмазы', 45000, 'freefire'),
    ('ff520', '520+52 Алмазы', 80000, 'freefire'),
    ('ff1060', '1060+106 Алмазы', 150000, 'freefire'),
    ('ff2180', '2180+218 Алмазы', 280000, 'freefire'),
    ('ff5600', '5600+560 Алмазы', 650000, 'freefire'),
    ('ffm', 'Месячный ваучер', 120000, 'freefire'),
    ('ffw', 'Недельный ваучер', 35000, 'freefire'),
    ('ml86', '86 Diamonds', 20000, 'mlbb'),
    ('ml172', '172 Diamonds', 40000, 'mlbb'),
    ('ml257', '257 Diamonds', 65000, 'mlbb'),
    ('ml344', '344 Diamonds', 91000, 'mlbb'),
    ('ml429', '429 Diamonds', 104000, 'mlbb'),
    ('ml514', '514 Diamonds', 125000, 'mlbb'),
    ('ml600', '600 Diamonds', 135000, 'mlbb'),
    ('ml706', '706 Diamonds', 155000, 'mlbb'),
    ('ml963', '963 Diamonds', 215000, 'mlbb'),
    ('ml1412', '1412 Diamonds', 300000, 'mlbb'),
    ('ml2367', '2367 Diamonds', 490000, 'mlbb'),
    ('ml2901', '2901 Diamonds', 585000, 'mlbb'),
    ('ml4738', '4738 Diamonds', 940000, 'mlbb'),
    ('ml2x100', '50+50=100 (2x)', 18000, 'mlbb'),
    ('ml2x300', '150+150=300 (2x)', 45000, 'mlbb'),
    ('ml2x500', '250+250=500 (2x)', 65000, 'mlbb'),
    ('ml2x1000', '500+500=1000 (2x)', 140000, 'mlbb'),
    ('mlw', 'Недельный MLBB', 30000, 'mlbb'),
    ('mlt', 'Сумеречный пропуск', 120000, 'mlbb'),
    ('bs30', '30 Gem', 18000, 'brawl'),
    ('bs80', '80 Gem', 45000, 'brawl'),
    ('bs170', '170 Gem', 88000, 'brawl'),
    ('bs360', '360 Gem', 172000, 'brawl'),
    ('bs950', '950 Gem', 410000, 'brawl'),
    ('bs2000', '2000 Gem', 810000, 'brawl'),
    ('bsbp', 'BP обычный', 85000, 'brawl'),
    ('bsbpp', 'BP Plus', 120000, 'brawl'),
    ('bspro', 'Pro Pass', 200000, 'brawl'),
    ('r100', '100 Robux', 19000, 'roblox'),
    ('r200', '200 Robux', 38000, 'roblox'),
    ('r300', '300 Robux', 55000, 'roblox'),
    ('r500', '500 Robux', 85000, 'roblox'),
    ('r1000', '1000 Robux', 170000, 'roblox'),
    ('p60', '60 UC', 13000, 'pubg'),
    ('p120', '120 UC', 26000, 'pubg'),
    ('p180', '180 UC', 39000, 'pubg'),
    ('p325', '325 UC', 65000, 'pubg'),
    ('p660', '660 UC', 125000, 'pubg'),
    ('p985', '985 UC', 185000, 'pubg'),
    ('p1320', '1320 UC', 240000, 'pubg'),
    ('p1800', '1800 UC', 320000, 'pubg'),
    ('p2460', '2460 UC', 440000, 'pubg'),
    ('p3850', '3850 UC', 590000, 'pubg'),
    ('p5650', '5650 UC', 900000, 'pubg'),
    ('p8100', '8100 UC', 1160000, 'pubg'),
    ('p16200', '16200 UC', 2300000, 'pubg'),
    ('tg50', '50 Stars', 15000, 'tgstars'),
    ('tg100', '100 Stars', 25000, 'tgstars'),
    ('tg200', '200 Stars', 50000, 'tgstars'),
    ('tg500', '500 Stars', 125000, 'tgstars'),
    ('tg1000', '1000 Stars', 250000, 'tgstars'),
]

# игра: (красивое имя, эмодзи, синонимы для поиска)
GAMES = {
    "standoff": ("Standoff 2", "🔫", ["standoff", "стандофф", "so2", "gold", "голд"]),
    "freefire": ("Free Fire", "🔥", ["freefire", "фрифаер", "фф", "ff", "алмазы", "ваучер"]),
    "mlbb":     ("Mobile Legends", "⚔️", ["mobile", "legends", "mlbb", "ml", "млбб", "diamonds", "пропуск"]),
    "brawl":    ("Brawl Stars", "⭐", ["brawl", "stars", "бравл", "bs", "gem", "gems", "pass"]),
    "roblox":   ("Roblox", "🧱", ["roblox", "роблокс", "robux", "робукс", "rbx"]),
    "pubg":     ("PUBG Mobile", "🎯", ["pubg", "пабг", "uc", "юс"]),
    "tgstars":  ("Telegram Stars", "✨", ["telegram", "tg", "тг", "stars", "star", "звезды", "stars"]),
}
ITEMS = {i[0]: {"id": i[0], "name": i[1], "price": i[2], "game": i[3]} for i in CATALOG}


def fmt(n: int) -> str:
    return f"{n:,}".replace(",", " ")


# ───────────────────────── Корзины (JSON-файл) ─────────────────────────
_lock = threading.Lock()


def _load() -> dict:
    try:
        with open(CARTS_FILE, encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def get_cart(uid: int) -> list:
    with _lock:
        return _load().get(str(uid), [])


def set_cart(uid: int, cart: list) -> None:
    with _lock:
        data = _load()
        data[str(uid)] = cart
        with open(CARTS_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False)


def cart_text(cart: list) -> str:
    if not cart:
        return "🛒 <b>Корзина пуста</b>\n\nНайдите товар: напишите в любом чате <code>@{bot} 100g</code>"
    lines, total = [], 0
    for n, iid in enumerate(cart, 1):
        it = ITEMS.get(iid)
        if not it:
            continue
        total += it["price"]
        lines.append(f"{n}. {GAMES[it['game']][1]} {GAMES[it['game']][0]} — {escape(it['name'])} — <b>{fmt(it['price'])}</b> so'm")
    return "🛒 <b>Ваша корзина</b>\n\n" + "\n".join(lines) + f"\n\n💰 Итого: <b>{fmt(total)} so'm</b>"


def cart_keyboard(cart: list) -> InlineKeyboardMarkup | None:
    if not cart:
        return None
    rows, row = [], []
    for n in range(len(cart)):
        row.append(InlineKeyboardButton(f"❌ {n + 1}", callback_data=f"cart:rm:{n}"))
        if len(row) == 5:
            rows.append(row)
            row = []
    if row:
        rows.append(row)
    rows.append([
        InlineKeyboardButton("✅ Оформить", callback_data="cart:checkout"),
        InlineKeyboardButton("🗑 Очистить", callback_data="cart:clear"),
    ])
    return InlineKeyboardMarkup(rows)


async def show_cart(update: Update, context: ContextTypes.DEFAULT_TYPE, edit: bool = False) -> None:
    uid = update.effective_user.id
    cart = get_cart(uid)
    text = cart_text(cart).replace("{bot}", context.bot.username)
    kb = cart_keyboard(cart)
    if edit and update.callback_query:
        await update.callback_query.edit_message_text(text, parse_mode=ParseMode.HTML, reply_markup=kb)
    else:
        await update.effective_message.reply_text(text, parse_mode=ParseMode.HTML, reply_markup=kb)


# ───────────────────────── Команды ─────────────────────────
def shop_button(section: str = "", label: str = "🛍 Открыть магазин") -> InlineKeyboardMarkup | None:
    if not WEBAPP_URL:
        return None
    url = WEBAPP_URL + (f"#{section}" if section else "")
    return InlineKeyboardMarkup([[InlineKeyboardButton(label, web_app=WebAppInfo(url=url))]])


async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    arg = context.args[0] if context.args else ""
    # deep-link из inline-карточки: ?start=buy_<id> или ?start=cart
    if arg.startswith("buy_") and arg[4:] in ITEMS:
        uid = update.effective_user.id
        cart = get_cart(uid)
        cart.append(arg[4:])
        set_cart(uid, cart)
        await update.message.reply_text(f"✅ Добавлено: {ITEMS[arg[4:]]['name']}")
        return await show_cart(update, context)
    if arg == "cart":
        return await show_cart(update, context)

    await update.message.reply_text(
        "👋 <b>Davronchik Shop</b> — донат в игры\n\n"
        "• Внизу слева кнопка <b>«🛍 Магазин»</b> — мини-приложение\n"
        "• /cart — ваша корзина\n"
        "• /stars — Telegram Stars\n"
        f"• В любом чате напишите <code>@{context.bot.username} 100g</code> — пришлю карточку товара",
        parse_mode=ParseMode.HTML, reply_markup=shop_button(),
    )


async def cmd_stars(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    prices = "\n".join(
        f"✨ {escape(i['name'])} — <b>{fmt(i['price'])}</b> so'm" for i in CATALOG_OBJS if i["game"] == "tgstars"
    )
    await update.message.reply_text(
        "⭐ <b>Telegram Stars</b>\n\n"
        "Внизу слева есть кнопка <b>«🛍 Магазин»</b> (мини-приложение) — нажмите её "
        "и выберите раздел Telegram Stars. Или жмите кнопку под сообщением 👇\n\n" + prices,
        parse_mode=ParseMode.HTML, reply_markup=shop_button("tgstars", "✨ Купить Stars"),
    )


async def cmd_cart(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await show_cart(update, context)


CATALOG_OBJS = list(ITEMS.values())


# ───────────────────────── Inline-режим: @bot 100g ─────────────────────────
def _numbers(text: str) -> set:
    return set(re.findall(r"\d+", re.sub(r"(?<=\d) (?=\d{3}\b)", "", text)))


def _words(item: dict) -> list:
    name, emoji, aliases = GAMES[item["game"]]
    return re.findall(r"[^\W\d_]+", (item["name"] + " " + name + " " + " ".join(aliases)).lower())


def search(query: str) -> list:
    q = query.lower().strip()
    if not q:  # пустой запрос — первые 3 пакета каждой игры
        out = []
        for g in GAMES:
            out += [i for i in CATALOG_OBJS if i["game"] == g][:3]
        return out
    q = re.sub(r"(?<=\d) (?=\d{3}\b)", "", q)
    tokens = re.findall(r"\d+|[^\W\d_]+", q)
    scored = []
    for it in CATALOG_OBJS:
        nums, words = _numbers(it["name"]), _words(it)
        score = 0
        for t in tokens:
            if t.isdigit():
                if t not in nums:
                    score = -1
                    break
                score += 2
            else:
                if not any(w.startswith(t) for w in words):
                    score = -1
                    break
                score += 1
                if t in re.findall(r"[^\W\d_]+", it["name"].lower()):
                    score += 1  # совпало слово прямо в названии товара — выше в выдаче
        if score > 0:
            scored.append((score, it))
    scored.sort(key=lambda x: (-x[0], x[1]["game"], x[1]["price"]))
    return [i for _, i in scored]


def item_card(it: dict) -> str:
    gname, emoji, _ = GAMES[it["game"]]
    return (
        f"{emoji} <b>{escape(gname)}</b>\n"
        f"📦 {escape(it['name'])}\n"
        f"💰 <b>{fmt(it['price'])} so'm</b>"
    )


async def inline_query(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    results = []
    bot = context.bot.username
    for it in search(update.inline_query.query)[:50]:
        gname, emoji, _ = GAMES[it["game"]]
        kb = InlineKeyboardMarkup([
            [InlineKeyboardButton("🛒 В корзину", callback_data=f"add:{it['id']}"),
             InlineKeyboardButton("📦 Заказать", url=f"https://t.me/{bot}?start=buy_{it['id']}")],
        ])
        kwargs = {}
        if ASSETS_URL:
            kwargs.update(thumbnail_url=f"{ASSETS_URL}/{it['game']}.png", thumbnail_width=128, thumbnail_height=128)
        results.append(InlineQueryResultArticle(
            id=it["id"],
            title=f"{it['name']} — {fmt(it['price'])} so'm",
            description=f"{emoji} {gname}",
            input_message_content=InputTextMessageContent(item_card(it), parse_mode=ParseMode.HTML),
            reply_markup=kb,
            **kwargs,
        ))
    await update.inline_query.answer(results, cache_time=30, is_personal=False)


# ───────────────────────── Кнопки ─────────────────────────
async def on_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    q = update.callback_query
    uid = q.from_user.id
    parts = q.data.split(":")

    if parts[0] == "add" and parts[1] in ITEMS:       # из inline-карточки в любом чате
        cart = get_cart(uid)
        cart.append(parts[1])
        set_cart(uid, cart)
        await q.answer(f"✅ {ITEMS[parts[1]]['name']} в корзине ({len(cart)}). Смотреть: /cart в боте", show_alert=True)
        return

    if parts[0] == "cart":
        cart = get_cart(uid)
        if parts[1] == "rm" and int(parts[2]) < len(cart):
            cart.pop(int(parts[2]))
            set_cart(uid, cart)
        elif parts[1] == "clear":
            set_cart(uid, [])
        elif parts[1] == "checkout":
            if not cart:
                await q.answer("Корзина пуста", show_alert=True)
                return
            context.user_data["await_id"] = True
            await q.answer()
            await q.message.reply_text("✍️ Отправьте одним сообщением ваш <b>ID / ник в игре</b> (или Telegram Stars — ваш @username):",
                                       parse_mode=ParseMode.HTML)
            return
        await q.answer()
        await show_cart(update, context, edit=True)


# ───────────────────────── Оформление заказа ─────────────────────────
def build_order(uid: int, game_id: str) -> tuple:
    cart = get_cart(uid)
    lines, total = [], 0
    for n, iid in enumerate(cart, 1):
        it = ITEMS[iid]
        total += it["price"]
        lines.append(f"{n}. {GAMES[it['game']][0]} — {it['name']} — {fmt(it['price'])} so'm")
    text = "Новый заказ:\n\n" + "\n".join(lines) + f"\n\nИтого: {fmt(total)} so'm\nID / Ник: {game_id}"
    return text, total


async def notify_admin(context: ContextTypes.DEFAULT_TYPE, user, text: str) -> None:
    if not ADMIN_ID:
        log.warning("ADMIN_ID не задан — заказ не отправлен админу:\n%s", text)
        return
    who = f"{user.full_name} (@{user.username})" if user.username else user.full_name
    await context.bot.send_message(
        ADMIN_ID, f"🆕 {escape(text)}\n\n👤 <a href=\"tg://user?id={user.id}\">{escape(who)}</a>",
        parse_mode=ParseMode.HTML,
    )


async def on_text(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    msg, user = update.message, update.effective_user

    # 1) ответ на «Отправьте ID» после «Оформить» в /cart
    if context.user_data.pop("await_id", False):
        text, total = build_order(user.id, msg.text.strip())
        await notify_admin(context, user, text)
        set_cart(user.id, [])
        await msg.reply_text(f"✅ Заказ принят! Сумма: <b>{fmt(total)} so'm</b>\nСкоро пришлю реквизиты для оплаты.",
                             parse_mode=ParseMode.HTML)
        return

    # 2) заказ из мини-приложения (оно открывает чат с готовым текстом)
    if "оформить заказ" in msg.text.lower():
        await notify_admin(context, user, msg.text)
        await msg.reply_text("✅ Заказ получен! Скоро пришлю реквизиты для оплаты.")
        return

    await msg.reply_text("Не понял 🙂 Команды: /cart, /stars. Или откройте магазин кнопкой внизу.")


# ───────────────────────── Запуск ─────────────────────────
async def post_init(app: Application) -> None:
    if WEBAPP_URL:  # кнопка мини-приложения внизу чата
        await app.bot.set_chat_menu_button(
            menu_button=MenuButtonWebApp(text="🛍 Магазин", web_app=WebAppInfo(url=WEBAPP_URL))
        )
    await app.bot.set_my_commands([
        ("start", "Начать"), ("stars", "Telegram Stars"), ("cart", "Моя корзина"),
    ])


def main() -> None:
    if not BOT_TOKEN:
        raise SystemExit("Задайте BOT_TOKEN (export BOT_TOKEN=...)")
    if not WEBAPP_URL:
        log.warning("WEBAPP_URL не задан — кнопка мини-приложения не появится")
    app = Application.builder().token(BOT_TOKEN).post_init(post_init).build()
    app.add_handler(CommandHandler("start", cmd_start))
    app.add_handler(CommandHandler("stars", cmd_stars))
    app.add_handler(CommandHandler("cart", cmd_cart))
    app.add_handler(InlineQueryHandler(inline_query))
    app.add_handler(CallbackQueryHandler(on_callback))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, on_text))
    log.info("Бот запущен")
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
