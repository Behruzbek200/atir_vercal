import os
import csv
import time
import sqlite3
import requests
import threading
from io import StringIO, BytesIO
from datetime import datetime

from flask import Flask, request
import telebot
from telebot import types
from deep_translator import GoogleTranslator

# ================= 4 TA ENVIRONMENT O'ZGARUVCHI =================
BOT_TOKEN = os.environ.get("BOT_TOKEN", "").strip()
ADMIN_ID_RAW = os.environ.get("ADMIN_ID", "").strip()
WEBHOOK_URL = os.environ.get("WEBHOOK_URL", "").strip().rstrip("/")
GOOGLE_SCRIPT_URL = os.environ.get("GOOGLE_SCRIPT_URL", "").strip()

SUPER_ADMIN_IDS = [
    int(x.strip()) for x in ADMIN_ID_RAW.split(",") if x.strip().isdigit()
]

DEFAULT_RECEIVER_EMAIL = "azizbektolqinjonov40@gmail.com"
DB_PATH = "store_premium.db"

bot = telebot.TeleBot(BOT_TOKEN, parse_mode="HTML", threaded=False)
app = Flask(__name__)

user_states = {}
temp_data = {}

ADMIN_MENU_BUTTONS = {
    "📂 Kategoriyalar boshqaruvi",
    "🛍 Mahsulotlar boshqaruvi",
    "📋 Buyurtmalar",
    "🎟 Promo-kodlar",
    "👮‍♂️ Adminlar boshqaruvi",
    "📧 Gmail sozlamalari",
    "🌐 Tillar boshqaruvi",
    "☎️ Aloqa matni",
    "📢 Rassilka",
    "📊 Statistika",
    "🏠 User menyuga qaytish",
    "❌ Bekor qilish"
}

# ================= TILLAR LUG'ATI =================
LANG_NAMES = {
    "uz": "🇺🇿 O'zbekcha",
    "ru": "🇷🇺 Русский",
    "en": "🇬🇧 English",
    "kz": "🇰🇿 Қазақша",
    "tj": "🇹🇯 Тоҷикӣ"
}

TRANSLATOR_CODES = {
    "uz": "uz",
    "ru": "ru",
    "en": "en",
    "kz": "kk",
    "tj": "tg"
}

TEXTS = {
    "uz": {
        "choose_lang": "🌐 <b>Tilni tanlang:</b>",
        "lang_changed": "✅ Til o'zgartirildi: <b>🇺🇿 O'zbekcha</b>",
        "welcome": (
            "✨ <b>DO'KONIMIZGA XUSH KELIBSIZ!</b>\n"
            "━━━━━━━━━━━━━━━\n"
            "💎 O'zingizga mos eksklyuziv mahsulotlarni tanlang va oson buyurtma bering:"
        ),
        "btn_catalog": "📂 Katalog",
        "btn_search": "🔍 Qidiruv",
        "btn_cart": "🛒 Savat",
        "btn_wishlist": "❤️ Sevimlilar",
        "btn_orders": "📦 Buyurtmalarim",
        "btn_lang": "🌐 Til",
        "btn_info": "☎️ Aloqa",
        "choose_cat": "📂 <b>Kategoriyani tanlang:</b>",
        "no_cats": "😔 Hozircha kategoriyalar mavjud emas.",
        "no_products": "😔 Bu bo'limda hozircha mahsulotlar yo'q.",
        "price_btn": "💎 Narxi: {price:,} so'm — Sotib olish / Savat",
        "wish_add": "🤍 Sevimlilarga qo'shish",
        "wish_added": "❤️ Sevimlilarda (O'chirish)",
        "wish_toast_add": "❤️ Sevimlilar ro'yxatiga saqlandi!",
        "wish_toast_rem": "💔 Sevimlilardan olib tashlandi.",
        "wish_empty": "💔 <b>Sevimlilar ro'yxatingiz bo'sh.</b>\n\nKatalogdan yoqqan mahsulotlaringizni ❤️ tugmasi orqali saqlab qo'yishingiz mumkin.",
        "wish_title": "❤️ <b>Sizning sevimli mahsulotlaringiz:</b>\n\n<i>Ko'rish va buyurtma berish uchun mahsulot ustiga bosing:</i>",
        "action_prompt": (
            "✨ <b>{name}</b>\n"
            "💰 Narxi: <b>{price:,} so'm</b>\n"
            "━━━━━━━━━━━━━━━\n"
            "👇 Qanday davom etamiz?"
        ),
        "btn_add_cart": "🛒 Savatga qo'shish",
        "btn_buy_now": "⚡ Hoziroq buyurtma berish",
        "added_to_cart": "✅ {name} savatga qo'shildi!",
        "cart_empty": "🛒 <b>Savatingiz hozircha bo'sh.</b>",
        "cart_title": "🛒 <b>SIZNING SAVATINGIZ:</b>\n━━━━━━━━━━━━━━━\n",
        "total": "💰 <b>JAMI SUMMA:</b> <code>{total:,} so'm</code>",
        "btn_checkout": "✅ Buyurtma berish",
        "btn_clear_cart": "🗑 Savatni tozalash",
        "cart_cleared": "🗑 Savat tozalandi.",
        "ask_promo": "🎟 <b>Promo-kodingiz bormi?</b>\nBo'lsa yozing yoki <b>O'tkazib yuborish</b> tugmasini bosing:",
        "btn_skip": "⏭ O'tkazib yuborish",
        "promo_applied": "✅ Promo-kod qo'llandi! Chegirma: <b>{disc}%</b>",
        "promo_invalid": "❌ Bunday promo-kod topilmadi. Davom etamiz:",
        "ask_name": "👤 <b>Ismingizni kiriting:</b>",
        "ask_phone": "📞 <b>Telefon raqamingizni yuboring:</b>",
        "btn_share_phone": "📲 Raqamni yuborish",
        "ask_address": "📍 <b>Yetkazib berish manzilini yozing yoki lokatsiya yuboring:</b>",
        "btn_share_loc": "📍 Lokatsiya yuboring",
        "order_success": (
            "🎉 <b>BUYURTMANGIZ QABUL QILINDI!</b>\n"
            "━━━━━━━━━━━━━━━\n"
            "🆔 Buyurtma raqami: <b>#{oid}</b>\n"
            "💰 Jami summa: <b>{total:,} so'm</b>\n\n"
            "✨ Tez orada operatorimiz siz bilan bog'lanadi!"
        ),
        "no_orders": "📦 Sizda hali buyurtmalar mavjud emas.",
        "your_orders": "📦 <b>SIZNING BUYURTMALARINGIZ:</b>\n━━━━━━━━━━━━━━━\n",
        "search_prompt": "🔍 <b>Qidirayotgan mahsulot nomini yozing:</b>",
        "search_not_found": "😔 Hech narsa topilmadi.",
        "btn_back": "⬅️ Orqaga",
        "btn_cancel": "❌ Bekor qilish",
        "cancelled": "❌ Amal bekor qilindi.",
        "status_new": "🕒 Kutilmoqda",
        "status_confirmed": "✅ Tasdiqlandi",
        "status_delivered": "🚚 Yetkazildi",
        "status_cancelled": "❌ Bekor qilindi"
    },
    "ru": {
        "choose_lang": "🌐 <b>Выберите язык:</b>",
        "lang_changed": "✅ Язык изменен: <b>🇷🇺 Русский</b>",
        "welcome": (
            "✨ <b>ДОБРО ПОЖАЛОВАТЬ В МАГАЗИН!</b>\n"
            "━━━━━━━━━━━━━━━\n"
            "💎 Выберите эксклюзивные товары и оформите заказ:"
        ),
        "btn_catalog": "📂 Каталог",
        "btn_search": "🔍 Поиск",
        "btn_cart": "🛒 Корзина",
        "btn_wishlist": "❤️ Избранное",
        "btn_orders": "📦 Мои заказы",
        "btn_lang": "🌐 Язык",
        "btn_info": "☎️ Контакты",
        "choose_cat": "📂 <b>Выберите категорию:</b>",
        "no_cats": "😔 Категорий пока нет.",
        "no_products": "😔 В этой категории пока нет товаров.",
        "price_btn": "💎 Цена: {price:,} сум — Купить / В корзину",
        "wish_add": "🤍 В избранное",
        "wish_added": "❤️ В избранном (Удалить)",
        "wish_toast_add": "❤️ Добавлено в избранное!",
        "wish_toast_rem": "💔 Удалено из избранного.",
        "wish_empty": "💔 <b>Ваш список избранного пуст.</b>\n\nСохраняйте понравившиеся товары нажатием на ❤️ в каталоге.",
        "wish_title": "❤️ <b>Ваши избранные товары:</b>\n\n<i>Нажмите на товар для просмотра и заказа:</i>",
        "action_prompt": (
            "✨ <b>{name}</b>\n"
            "💰 Цена: <b>{price:,} сум</b>\n"
            "━━━━━━━━━━━━━━━\n"
            "👇 Выберите действие:"
        ),
        "btn_add_cart": "🛒 Добавить в корзину",
        "btn_buy_now": "⚡ Заказать сейчас",
        "added_to_cart": "✅ {name} добавлен в корзину!",
        "cart_empty": "🛒 <b>Ваша корзина пуста.</b>",
        "cart_title": "🛒 <b>ВАША КОРЗИНА:</b>\n━━━━━━━━━━━━━━━\n",
        "total": "💰 <b>ИТОГО:</b> <code>{total:,} сум</code>",
        "btn_checkout": "✅ Оформить заказ",
        "btn_clear_cart": "🗑 Очистить корзину",
        "cart_cleared": "🗑 Корзина очищена.",
        "ask_promo": "🎟 <b>Есть промокод?</b>\nВведите его или нажмите <b>Пропустить</b>:",
        "btn_skip": "⏭ Пропустить",
        "promo_applied": "✅ Промокод применен! Скидка: <b>{disc}%</b>",
        "promo_invalid": "❌ Неверный промокод. Продолжаем:",
        "ask_name": "👤 <b>Введите ваше имя:</b>",
        "ask_phone": "📞 <b>Отправьте ваш номер телефона:</b>",
        "btn_share_phone": "📲 Отправить номер",
        "ask_address": "📍 <b>Введите адрес доставки или отправьте геолокацию:</b>",
        "btn_share_loc": "📍 Отправить геолокацию",
        "order_success": (
            "🎉 <b>ВАШ ЗАКАЗ ПРИНЯТ!</b>\n"
            "━━━━━━━━━━━━━━━\n"
            "🆔 Номер заказа: <b>#{oid}</b>\n"
            "💰 Итого: <b>{total:,} сум</b>\n\n"
            "✨ Наш оператор скоро свяжется с вами!"
        ),
        "no_orders": "📦 У вас пока нет заказов.",
        "your_orders": "📦 <b>ВАШИ ЗАКАЗЫ:</b>\n━━━━━━━━━━━━━━━\n",
        "search_prompt": "🔍 <b>Введите название товара:</b>",
        "search_not_found": "😔 Ничего не найдено.",
        "btn_back": "⬅️ Назад",
        "btn_cancel": "❌ Отмена",
        "cancelled": "❌ Действие отменено.",
        "status_new": "🕒 В ожидании",
        "status_confirmed": "✅ Подтвержден",
        "status_delivered": "🚚 Доставлен",
        "status_cancelled": "❌ Отменен"
    },
    "en": {
        "choose_lang": "🌐 <b>Choose your language:</b>",
        "lang_changed": "✅ Language changed: <b>🇬🇧 English</b>",
        "welcome": (
            "✨ <b>WELCOME TO OUR STORE!</b>\n"
            "━━━━━━━━━━━━━━━\n"
            "💎 Explore exclusive products and order easily:"
        ),
        "btn_catalog": "📂 Catalog",
        "btn_search": "🔍 Search",
        "btn_cart": "🛒 Cart",
        "btn_wishlist": "❤️ Wishlist",
        "btn_orders": "📦 My Orders",
        "btn_lang": "🌐 Language",
        "btn_info": "☎️ Contact",
        "choose_cat": "📂 <b>Select a category:</b>",
        "no_cats": "😔 No categories available yet.",
        "no_products": "😔 No products in this category yet.",
        "price_btn": "💎 Price: {price:,} UZS — Buy / Cart",
        "wish_add": "🤍 Add to Wishlist",
        "wish_added": "❤️ In Wishlist (Remove)",
        "wish_toast_add": "❤️ Saved to your Wishlist!",
        "wish_toast_rem": "💔 Removed from Wishlist.",
        "wish_empty": "💔 <b>Your Wishlist is empty.</b>\n\nSave your favorite items using the ❤️ button.",
        "wish_title": "❤️ <b>Your Wishlist:</b>\n\n<i>Tap an item to view and order:</i>",
        "action_prompt": (
            "✨ <b>{name}</b>\n"
            "💰 Price: <b>{price:,} UZS</b>\n"
            "━━━━━━━━━━━━━━━\n"
            "👇 Choose an action:"
        ),
        "btn_add_cart": "🛒 Add to Cart",
        "btn_buy_now": "⚡ Order Now",
        "added_to_cart": "✅ {name} added to cart!",
        "cart_empty": "🛒 <b>Your cart is empty.</b>",
        "cart_title": "🛒 <b>YOUR CART:</b>\n━━━━━━━━━━━━━━━\n",
        "total": "💰 <b>TOTAL:</b> <code>{total:,} UZS</code>",
        "btn_checkout": "✅ Checkout",
        "btn_clear_cart": "🗑 Clear Cart",
        "cart_cleared": "🗑 Cart cleared.",
        "ask_promo": "🎟 <b>Have a promo code?</b>\nEnter it or press <b>Skip</b>:",
        "btn_skip": "⏭ Skip",
        "promo_applied": "✅ Promo code applied! Discount: <b>{disc}%</b>",
        "promo_invalid": "❌ Invalid promo code. Continuing:",
        "ask_name": "👤 <b>Enter your name:</b>",
        "ask_phone": "📞 <b>Send your phone number:</b>",
        "btn_share_phone": "📲 Share Phone Number",
        "ask_address": "📍 <b>Enter delivery address or send location:</b>",
        "btn_share_loc": "📍 Send Location",
        "order_success": (
            "🎉 <b>ORDER CONFIRMED!</b>\n"
            "━━━━━━━━━━━━━━━\n"
            "🆔 Order ID: <b>#{oid}</b>\n"
            "💰 Total: <b>{total:,} UZS</b>\n\n"
            "✨ Our manager will contact you shortly!"
        ),
        "no_orders": "📦 You have no orders yet.",
        "your_orders": "📦 <b>YOUR ORDERS:</b>\n━━━━━━━━━━━━━━━\n",
        "search_prompt": "🔍 <b>Enter product name:</b>",
        "search_not_found": "😔 Nothing found.",
        "btn_back": "⬅️ Back",
        "btn_cancel": "❌ Cancel",
        "cancelled": "❌ Action cancelled.",
        "status_new": "🕒 Pending",
        "status_confirmed": "✅ Confirmed",
        "status_delivered": "🚚 Delivered",
        "status_cancelled": "❌ Cancelled"
    },
    "kz": {
        "choose_lang": "🌐 <b>Тілді таңдаңыз:</b>",
        "lang_changed": "✅ Тіл өзгертілді: <b>🇰🇿 Қазақша</b>",
        "welcome": (
            "✨ <b>ДҮКЕНІМІЗГЕ ҚОШ КЕЛДІҢІЗ!</b>\n"
            "━━━━━━━━━━━━━━━\n"
            "💎 Эксклюзивті өнімдерді таңдап, оңай тапсырыс беріңіз:"
        ),
        "btn_catalog": "📂 Каталог",
        "btn_search": "🔍 Іздеу",
        "btn_cart": "🛒 Себет",
        "btn_wishlist": "❤️ Таңдаулылар",
        "btn_orders": "📦 Тапсырыстарым",
        "btn_lang": "🌐 Тіл",
        "btn_info": "☎️ Байланыс",
        "choose_cat": "📂 <b>Санатты таңдаңыз:</b>",
        "no_cats": "😔 Санаттар әлі жоқ.",
        "no_products": "😔 Бұл бөлімде тауарлар жоқ.",
        "price_btn": "💎 Бағасы: {price:,} сум — Сатып алу / Себет",
        "wish_add": "🤍 Таңдаулыларға қосу",
        "wish_added": "❤️ Таңдаулыларда (Өшіру)",
        "wish_toast_add": "❤️ Таңдаулыларға сақталды!",
        "wish_toast_rem": "💔 Таңдаулылардан өшірілді.",
        "wish_empty": "💔 <b>Таңдаулылар тізімі бос.</b>",
        "wish_title": "❤️ <b>Таңдаулы тауарларыңыз:</b>",
        "action_prompt": "✨ <b>{name}</b>\n💰 Бағасы: <b>{price:,} сум</b>\n━━━━━━━━━━━━━━━\n👇 Әрекетті таңдаңыз:",
        "btn_add_cart": "🛒 Себетке қосу",
        "btn_buy_now": "⚡ Қазір тапсырыс беру",
        "added_to_cart": "✅ {name} себетке қосылды!",
        "cart_empty": "🛒 <b>Себетіңіз бос.</b>",
        "cart_title": "🛒 <b>СІЗДІҢ СЕБЕТІҢІЗ:</b>\n━━━━━━━━━━━━━━━\n",
        "total": "💰 <b>БАРЛЫҒЫ:</b> <code>{total:,} сум</code>",
        "btn_checkout": "✅ Тапсырыс беру",
        "btn_clear_cart": "🗑 Себетті тазалау",
        "cart_cleared": "🗑 Себет тазаланды.",
        "ask_promo": "🎟 <b>Промо-кодыңыз бар ма?</b>",
        "btn_skip": "⏭ Өткізіп жіберу",
        "promo_applied": "✅ Промо-код қолданылды! Жеңілдік: <b>{disc}%</b>",
        "promo_invalid": "❌ Қате промо-код.",
        "ask_name": "👤 <b>Атыңызды енгізіңіз:</b>",
        "ask_phone": "📞 <b>Телефон нөміріңізді жіберіңіз:</b>",
        "btn_share_phone": "📲 Нөмірді жіберу",
        "ask_address": "📍 <b>Мекенжайды жазыңыз немесе локация жіберіңіз:</b>",
        "btn_share_loc": "📍 Локация жіберу",
        "order_success": "🎉 <b>ТАПСЫРЫСЫҢЫЗ ҚАБЫЛДАНДЫ!</b>\n━━━━━━━━━━━━━━━\n🆔 Тапсырыс: <b>#{oid}</b>\n💰 Сомасы: <b>{total:,} сум</b>",
        "no_orders": "📦 Тапсырыстарыңыз жоқ.",
        "your_orders": "📦 <b>ТАПСЫРЫСТАРЫҢЫЗ:</b>\n━━━━━━━━━━━━━━━\n",
        "search_prompt": "🔍 <b>Тауар атауын жазыңыз:</b>",
        "search_not_found": "😔 Ештеңе табылмады.",
        "btn_back": "⬅️ Артқа",
        "btn_cancel": "❌ Бас тарту",
        "cancelled": "❌ Әрекет тоқтатылды.",
        "status_new": "🕒 Күтілуде",
        "status_confirmed": "✅ Расталды",
        "status_delivered": "🚚 Жеткізілді",
        "status_cancelled": "❌ Бас тартылды"
    },
    "tj": {
        "choose_lang": "🌐 <b>Забонро интихоб кунед:</b>",
        "lang_changed": "✅ Забон иваз шуд: <b>🇹🇯 Тоҷикӣ</b>",
        "welcome": (
            "✨ <b>БА МАҒОЗАИ МО ХУШ ОМАДЕД!</b>\n"
            "━━━━━━━━━━━━━━━\n"
            "💎 Маҳсулоти беҳтаринро интихоб кунед ва фармоиш диҳед:"
        ),
        "btn_catalog": "📂 Каталог",
        "btn_search": "🔍 Ҷустуҷӯ",
        "btn_cart": "🛒 Сабад",
        "btn_wishlist": "❤️ Дӯстдоштаҳо",
        "btn_orders": "📦 Фармоишҳоям",
        "btn_lang": "🌐 Забон",
        "btn_info": "☎️ Тамос",
        "choose_cat": "📂 <b>Категорияро интихоб кунед:</b>",
        "no_cats": "😔 Категорияҳо нестанд.",
        "no_products": "😔 Дар ин бахш маҳсулот нест.",
        "price_btn": "💎 Нарх: {price:,} сум — Харид / Сабад",
        "wish_add": "🤍 Ба дӯстдоштаҳо",
        "wish_added": "❤️ Дар дӯстдоштаҳо (Нест кардан)",
        "wish_toast_add": "❤️ Ба дӯстдоштаҳо илова шуд!",
        "wish_toast_rem": "💔 Аз дӯстдоштаҳо хориҷ шуд.",
        "wish_empty": "💔 <b>Рӯйхати дӯстдоштаҳо холӣ аст.</b>",
        "wish_title": "❤️ <b>Маҳсулоти дӯстдоштаи шумо:</b>",
        "action_prompt": "✨ <b>{name}</b>\n💰 Нарх: <b>{price:,} сум</b>\n━━━━━━━━━━━━━━━\n👇 Амалро интихоб кунед:",
        "btn_add_cart": "🛒 Ба сабад",
        "btn_buy_now": "⚡ Ҳозир фармоиш додан",
        "added_to_cart": "✅ {name} ба сабад илова шуд!",
        "cart_empty": "🛒 <b>Сабади шумо холӣ аст.</b>",
        "cart_title": "🛒 <b>САБАДИ ШУМО:</b>\n━━━━━━━━━━━━━━━\n",
        "total": "💰 <b>ҲАМАГӢ:</b> <code>{total:,} сум</code>",
        "btn_checkout": "✅ Фармоиш додан",
        "btn_clear_cart": "🗑 Тоза кардани сабад",
        "cart_cleared": "🗑 Сабад тоза шуд.",
        "ask_promo": "🎟 <b>Промо-код доред?</b>",
        "btn_skip": "⏭ Гузаштан",
        "promo_applied": "✅ Промо-код қабул шуд! Тахфиф: <b>{disc}%</b>",
        "promo_invalid": "❌ Промо-коди нодуруст.",
        "ask_name": "👤 <b>Номи худро нависед:</b>",
        "ask_phone": "📞 <b>Рақами телефони худро фиристед:</b>",
        "btn_share_phone": "📲 Фиристодани рақам",
        "ask_address": "📍 <b>Суроғаро нависед ё локатсия фиристед:</b>",
        "btn_share_loc": "📍 Фиристодани локатсия",
        "order_success": "🎉 <b>ФАРМОИШИ ШУМО ҚАБУЛ ШУД!</b>\n━━━━━━━━━━━━━━━\n🆔 Рақам: <b>#{oid}</b>\n💰 Ҳамагӣ: <b>{total:,} сум</b>",
        "no_orders": "📦 Шумо ҳоло фармоиш надоред.",
        "your_orders": "📦 <b>ФАРМОИШҲОИ ШУМО:</b>\n━━━━━━━━━━━━━━━\n",
        "search_prompt": "🔍 <b>Номи маҳсулотро нависед:</b>",
        "search_not_found": "😔 Ҳеҷ чиз ёфт нашуд.",
        "btn_back": "⬅️ Ба қафо",
        "btn_cancel": "❌ Бекор кардан",
        "cancelled": "❌ Амал бекор карда шуд.",
        "status_new": "🕒 Дар интизорӣ",
        "status_confirmed": "✅ Тасдиқ шуд",
        "status_delivered": "🚚 Расонида шуд",
        "status_cancelled": "❌ Бекор шуд"
    }
}


# ================= MA'LUMOTLAR BAZASI =================
def db_connect():
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = db_connect()
    c = conn.cursor()

    c.execute("""CREATE TABLE IF NOT EXISTS users (
        user_id INTEGER PRIMARY KEY,
        full_name TEXT,
        username TEXT,
        lang TEXT DEFAULT 'uz',
        joined_at TEXT
    )""")

    c.execute("""CREATE TABLE IF NOT EXISTS admins (
        user_id INTEGER PRIMARY KEY,
        username TEXT,
        added_by INTEGER
    )""")

    c.execute("""CREATE TABLE IF NOT EXISTS categories (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name_uz TEXT,
        name_ru TEXT,
        name_en TEXT
    )""")

    c.execute("""CREATE TABLE IF NOT EXISTS products (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        cat_id INTEGER,
        name TEXT,
        description TEXT,
        price INTEGER,
        media_type TEXT DEFAULT '',
        media_id TEXT DEFAULT '',
        in_stock INTEGER DEFAULT 1
    )""")

    c.execute("""CREATE TABLE IF NOT EXISTS wishlist (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        product_id INTEGER,
        UNIQUE(user_id, product_id)
    )""")

    c.execute("""CREATE TABLE IF NOT EXISTS cart (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        product_id INTEGER,
        price INTEGER,
        qty INTEGER DEFAULT 1
    )""")

    c.execute("""CREATE TABLE IF NOT EXISTS orders (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        tg_name TEXT,
        tg_username TEXT,
        customer_name TEXT,
        phone TEXT,
        address TEXT,
        items_text TEXT,
        total INTEGER,
        lang TEXT,
        status TEXT DEFAULT 'new',
        created_at TEXT
    )""")

    c.execute("""CREATE TABLE IF NOT EXISTS promocodes (
        code TEXT PRIMARY KEY,
        discount INTEGER
    )""")

    c.execute("""CREATE TABLE IF NOT EXISTS settings (
        key TEXT PRIMARY KEY,
        value TEXT
    )""")

    c.execute("""CREATE TABLE IF NOT EXISTS trans_cache (
        src_text TEXT,
        target_lang TEXT,
        translated TEXT,
        PRIMARY KEY (src_text, target_lang)
    )""")

    c.execute("INSERT OR IGNORE INTO settings (key, value) VALUES ('receiver_email', ?)", (DEFAULT_RECEIVER_EMAIL,))
    c.execute("INSERT OR IGNORE INTO settings (key, value) VALUES ('gmail_enabled', '1')")
    c.execute("INSERT OR IGNORE INTO settings (key, value) VALUES ('active_langs', 'uz,ru,en,kz,tj')")
    c.execute("INSERT OR IGNORE INTO settings (key, value) VALUES ('shop_info', ?)",
              ("🏪 <b>ONLINE STORE</b>\n━━━━━━━━━━━━━━━\n📍 <b>Manzil:</b> Toshkent shahri\n⏰ <b>Ish vaqti:</b> 09:00 - 22:00\n🚚 O'zbekiston bo'ylab yetkazib berish!\n👨‍💼 <b>Menejer:</b> @admin",))

    for sid in SUPER_ADMIN_IDS:
        c.execute("INSERT OR IGNORE INTO admins (user_id, username, added_by) VALUES (?, 'SuperAdmin', 0)", (sid,))

    conn.commit()
    conn.close()


# ================= AVTOMATIK TARJIMON (KESH BILAN) =================
def auto_tr(text, lang):
    if not text or lang == "uz":
        return text
    target = TRANSLATOR_CODES.get(lang, lang)
    conn = db_connect()
    row = conn.execute(
        "SELECT translated FROM trans_cache WHERE src_text=? AND target_lang=?",
        (text, target)
    ).fetchone()
    if row:
        conn.close()
        return row["translated"]
    try:
        translated = GoogleTranslator(source="auto", target=target).translate(text)
        if translated:
            conn.execute(
                "INSERT OR REPLACE INTO trans_cache (src_text, target_lang, translated) VALUES (?, ?, ?)",
                (text, target, translated)
            )
            conn.commit()
            conn.close()
            return translated
    except Exception as e:
        print(f"[TARJIMA XATO]: {e}")
    conn.close()
    return text


def get_setting(key, default=""):
    conn = db_connect()
    row = conn.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
    conn.close()
    return row["value"] if row else default


def set_setting(key, value):
    conn = db_connect()
    conn.execute("INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)", (key, str(value)))
    conn.commit()
    conn.close()


def get_user_lang(user_id):
    conn = db_connect()
    row = conn.execute("SELECT lang FROM users WHERE user_id=?", (user_id,)).fetchone()
    conn.close()
    return row["lang"] if row and row["lang"] in TEXTS else "uz"


def t(user_id, key, **kwargs):
    lang = get_user_lang(user_id)
    text = TEXTS.get(lang, TEXTS["uz"]).get(key, TEXTS["uz"].get(key, key))
    return text.format(**kwargs) if kwargs else text


def is_admin(user_id):
    if user_id in SUPER_ADMIN_IDS:
        return True
    conn = db_connect()
    row = conn.execute("SELECT user_id FROM admins WHERE user_id=?", (user_id,)).fetchone()
    conn.close()
    return bool(row)


def get_all_admin_ids():
    conn = db_connect()
    rows = conn.execute("SELECT user_id FROM admins").fetchall()
    conn.close()
    ids = set(SUPER_ADMIN_IDS)
    for r in rows:
        ids.add(r["user_id"])
    return list(ids)


def is_in_wishlist(user_id, product_id):
    conn = db_connect()
    row = conn.execute("SELECT id FROM wishlist WHERE user_id=? AND product_id=?", (user_id, product_id)).fetchone()
    conn.close()
    return bool(row)


# ================= PAROLSIZ GMAIL YUBORISH =================
def send_gmail_no_password(subject, payload_dict, notify_admin_id=None):
    def _send():
        if get_setting("gmail_enabled", "1") != "1":
            return
        receiver = get_setting("receiver_email", DEFAULT_RECEIVER_EMAIL).strip()
        if not receiver:
            return
        if not GOOGLE_SCRIPT_URL:
            if notify_admin_id:
                bot.send_message(notify_admin_id, "⚠️ Render Environment'da <code>GOOGLE_SCRIPT_URL</code> kiritilmagan!")
            return
        try:
            rows_html = "".join(
                f"<tr><td style='padding:8px;border:1px solid #ddd;background:#f9f9f9;'><b>{k}</b></td>"
                f"<td style='padding:8px;border:1px solid #ddd;'>{v}</td></tr>"
                for k, v in payload_dict.items()
            )
            html_body = f"""
            <div style="font-family:Arial,sans-serif;max-width:600px;">
                <h2 style="color:#2c3e50;">{subject}</h2>
                <table style="border-collapse:collapse;width:100%;">{rows_html}</table>
            </div>
            """
            resp = requests.post(
                GOOGLE_SCRIPT_URL,
                json={"to": receiver, "subject": subject, "html": html_body},
                timeout=20
            )
            if notify_admin_id:
                if resp.status_code == 200 and '"ok"' in resp.text:
                    bot.send_message(
                        notify_admin_id,
                        f"✅ <b>Email muvaffaqiyatli yuborildi!</b>\n📬 Manzil: <code>{receiver}</code>"
                    )
                else:
                    bot.send_message(
                        notify_admin_id,
                        f"⚠️ <b>Javob:</b> HTTP {resp.status_code}\n<code>{resp.text[:200]}</code>"
                    )
        except Exception as e:
            print(f"[GMAIL XATOLIK]: {e}")
            if notify_admin_id:
                bot.send_message(notify_admin_id, f"❌ <b>Email ulanish xatoligi:</b> <code>{e}</code>")

    threading.Thread(target=_send, daemon=True).start()


# ================= KLAVIATURALAR =================
def main_menu_kb(user_id):
    kb = types.ReplyKeyboardMarkup(resize_keyboard=True, row_width=2)
    kb.add(
        types.KeyboardButton(t(user_id, "btn_catalog")),
        types.KeyboardButton(t(user_id, "btn_search"))
    )
    kb.add(
        types.KeyboardButton(t(user_id, "btn_cart")),
        types.KeyboardButton(t(user_id, "btn_wishlist"))
    )
    kb.add(
        types.KeyboardButton(t(user_id, "btn_orders")),
        types.KeyboardButton(t(user_id, "btn_lang"))
    )
    kb.add(types.KeyboardButton(t(user_id, "btn_info")))
    if is_admin(user_id):
        kb.add(types.KeyboardButton("⚙️ Admin Panel"))
    return kb


def lang_inline_kb():
    active = get_setting("active_langs", "uz,ru,en,kz,tj").split(",")
    kb = types.InlineKeyboardMarkup(row_width=2)
    btns = [types.InlineKeyboardButton(LANG_NAMES[code], callback_data=f"setlang_{code}")
            for code in active if code in LANG_NAMES]
    kb.add(*btns)
    return kb


def admin_menu_kb():
    kb = types.ReplyKeyboardMarkup(resize_keyboard=True, row_width=2)
    kb.add(
        types.KeyboardButton("📂 Kategoriyalar boshqaruvi"),
        types.KeyboardButton("🛍 Mahsulotlar boshqaruvi")
    )
    kb.add(
        types.KeyboardButton("📋 Buyurtmalar"),
        types.KeyboardButton("🎟 Promo-kodlar")
    )
    kb.add(
        types.KeyboardButton("👮‍♂️ Adminlar boshqaruvi"),
        types.KeyboardButton("📧 Gmail sozlamalari")
    )
    kb.add(
        types.KeyboardButton("🌐 Tillar boshqaruvi"),
        types.KeyboardButton("☎️ Aloqa matni")
    )
    kb.add(
        types.KeyboardButton("📢 Rassilka"),
        types.KeyboardButton("📊 Statistika")
    )
    kb.add(types.KeyboardButton("🏠 User menyuga qaytish"))
    return kb


def admin_cancel_kb():
    kb = types.ReplyKeyboardMarkup(resize_keyboard=True)
    kb.add(types.KeyboardButton("❌ Bekor qilish"))
    return kb


# ================= /START VA TIL =================
@bot.message_handler(commands=["start"])
def cmd_start(message):
    uid = message.from_user.id
    uname = (message.from_user.username or "").lower()
    user_states.pop(uid, None)
    temp_data.pop(uid, None)

    conn = db_connect()
    exists = conn.execute("SELECT user_id FROM users WHERE user_id=?", (uid,)).fetchone()
    if not exists:
        conn.execute(
            "INSERT INTO users (user_id, full_name, username, lang, joined_at) VALUES (?, ?, ?, 'uz', ?)",
            (uid, message.from_user.full_name, uname, datetime.now().strftime("%Y-%m-%d %H:%M"))
        )
        conn.commit()
        conn.close()
        bot.send_message(uid, "🌐 <b>Tilni tanlang / Выберите язык / Choose language:</b>", reply_markup=lang_inline_kb())
    else:
        conn.execute("UPDATE users SET username=?, full_name=? WHERE user_id=?", (uname, message.from_user.full_name, uid))
        conn.commit()
        conn.close()
        bot.send_message(uid, t(uid, "welcome"), reply_markup=main_menu_kb(uid))


@bot.callback_query_handler(func=lambda c: c.data.startswith("setlang_"))
def cb_set_lang(call):
    uid = call.from_user.id
    code = call.data.split("_")[1]
    conn = db_connect()
    conn.execute("UPDATE users SET lang=? WHERE user_id=?", (code, uid))
    conn.commit()
    conn.close()

    bot.answer_callback_query(call.id, "✅")
    try:
        bot.delete_message(uid, call.message.message_id)
    except Exception:
        pass
    bot.send_message(uid, f"{t(uid, 'lang_changed')}\n\n{t(uid, 'welcome')}", reply_markup=main_menu_kb(uid))


# ================= BEKOR QILISH HANDLERI =================
@bot.message_handler(func=lambda m: m.text in [TEXTS[l]["btn_cancel"] for l in TEXTS])
def handle_cancel(message):
    uid = message.from_user.id
    st = user_states.pop(uid, None)
    temp_data.pop(uid, None)
    if is_admin(uid) and st and st.startswith("adm_"):
        bot.send_message(uid, "❌ Bekor qilindi.", reply_markup=admin_menu_kb())
    else:
        bot.send_message(uid, t(uid, "cancelled"), reply_markup=main_menu_kb(uid))


# ================= ADMIN PANEL ASOSIY TUGMALARI =================
@bot.message_handler(commands=["admin"])
@bot.message_handler(func=lambda m: m.text == "⚙️ Admin Panel" and is_admin(m.from_user.id))
def cmd_admin(message):
    uid = message.from_user.id
    if not is_admin(uid):
        return
    user_states.pop(uid, None)
    temp_data.pop(uid, None)
    bot.send_message(uid, "⚙️ <b>ADMIN BOSHQARUV PANELI</b>\n━━━━━━━━━━━━━━━", reply_markup=admin_menu_kb())


@bot.message_handler(func=lambda m: m.text == "🏠 User menyuga qaytish" and is_admin(m.from_user.id))
def admin_to_user(message):
    uid = message.from_user.id
    user_states.pop(uid, None)
    temp_data.pop(uid, None)
    bot.send_message(uid, t(uid, "welcome"), reply_markup=main_menu_kb(uid))


# --- 1. KATEGORIYALAR BOSHQARUVI ---
@bot.message_handler(func=lambda m: m.text == "📂 Kategoriyalar boshqaruvi" and is_admin(m.from_user.id))
def adm_cats_menu(message):
    uid = message.from_user.id
    user_states.pop(uid, None)
    conn = db_connect()
    cats = conn.execute("SELECT id, name_uz FROM categories").fetchall()
    conn.close()

    kb = types.InlineKeyboardMarkup(row_width=1)
    kb.add(types.InlineKeyboardButton("➕ Yangi kategoriya qo'shish", callback_data="adm_cat_add"))
    for c in cats:
        kb.add(types.InlineKeyboardButton(f"📁 {c['name_uz']}", callback_data=f"adm_cat_item_{c['id']}"))
    bot.send_message(uid, "📂 <b>Kategoriyalar ro'yxati:</b>", reply_markup=kb)


@bot.callback_query_handler(func=lambda c: c.data == "adm_cat_add" and is_admin(c.from_user.id))
def adm_cat_add_prompt(call):
    uid = call.from_user.id
    user_states[uid] = "adm_cat_names"
    bot.send_message(uid, "📂 Kategoriya nomini yozing:\n<i>(Boshqa tillarga avtomatik tarjima qilinadi)</i>", reply_markup=admin_cancel_kb())


@bot.message_handler(func=lambda m: user_states.get(m.from_user.id) == "adm_cat_names" and m.text not in ADMIN_MENU_BUTTONS and is_admin(m.from_user.id))
def adm_save_cat(message):
    uid = message.from_user.id
    parts = [p.strip() for p in message.text.split("|")]
    uz = parts[0]
    ru = parts[1] if len(parts) > 1 else auto_tr(uz, "ru")
    en = parts[2] if len(parts) > 2 else auto_tr(uz, "en")

    conn = db_connect()
    conn.execute("INSERT INTO categories (name_uz, name_ru, name_en) VALUES (?, ?, ?)", (uz, ru, en))
    conn.commit()
    conn.close()
    user_states.pop(uid, None)
    bot.send_message(uid, f"✅ Kategoriya qo'shildi: <b>{uz}</b>", reply_markup=admin_menu_kb())


@bot.callback_query_handler(func=lambda c: c.data.startswith("adm_cat_item_") and is_admin(c.from_user.id))
def adm_cat_item_actions(call):
    cid = int(call.data.split("_")[3])
    conn = db_connect()
    cat = conn.execute("SELECT * FROM categories WHERE id=?", (cid,)).fetchone()
    conn.close()
    if not cat:
        return

    kb = types.InlineKeyboardMarkup(row_width=2)
    kb.add(
        types.InlineKeyboardButton("✏️ Nomini tahrirlash", callback_data=f"adm_catedit_{cid}"),
        types.InlineKeyboardButton("🗑 O'chirish", callback_data=f"adm_catdel_{cid}")
    )
    bot.edit_message_text(f"📁 <b>{cat['name_uz']}</b>", call.from_user.id, call.message.message_id, reply_markup=kb)


@bot.callback_query_handler(func=lambda c: c.data.startswith("adm_catedit_") and is_admin(c.from_user.id))
def adm_cat_edit_prompt(call):
    uid = call.from_user.id
    temp_data[uid] = {"edit_cat_id": int(call.data.split("_")[2])}
    user_states[uid] = "adm_cat_edit_save"
    bot.send_message(uid, "✏️ Kategoriya yangi nomini yozing:", reply_markup=admin_cancel_kb())


@bot.message_handler(func=lambda m: user_states.get(m.from_user.id) == "adm_cat_edit_save" and m.text not in ADMIN_MENU_BUTTONS and is_admin(m.from_user.id))
def adm_cat_edit_save(message):
    uid = message.from_user.id
    cid = temp_data[uid]["edit_cat_id"]
    parts = [p.strip() for p in message.text.split("|")]
    uz = parts[0]
    ru = parts[1] if len(parts) > 1 else auto_tr(uz, "ru")
    en = parts[2] if len(parts) > 2 else auto_tr(uz, "en")

    conn = db_connect()
    conn.execute("UPDATE categories SET name_uz=?, name_ru=?, name_en=? WHERE id=?", (uz, ru, en, cid))
    conn.commit()
    conn.close()
    user_states.pop(uid, None)
    bot.send_message(uid, "✅ Kategoriya yangilandi!", reply_markup=admin_menu_kb())


@bot.callback_query_handler(func=lambda c: c.data.startswith("adm_catdel_") and is_admin(c.from_user.id))
def adm_cat_delete(call):
    cid = int(call.data.split("_")[2])
    conn = db_connect()
    conn.execute("DELETE FROM products WHERE cat_id=?", (cid,))
    conn.execute("DELETE FROM categories WHERE id=?", (cid,))
    conn.commit()
    conn.close()
    bot.answer_callback_query(call.id, "🗑 Kategoriya o'chirildi!", show_alert=True)
    bot.delete_message(call.from_user.id, call.message.message_id)


# --- 2. MAHSULOTLAR BOSHQARUVI ---
@bot.message_handler(func=lambda m: m.text == "🛍 Mahsulotlar boshqaruvi" and is_admin(m.from_user.id))
def adm_prods_menu(message):
    uid = message.from_user.id
    user_states.pop(uid, None)
    conn = db_connect()
    prods = conn.execute("SELECT id, name, price, in_stock FROM products ORDER BY id DESC").fetchall()
    conn.close()

    kb = types.InlineKeyboardMarkup(row_width=1)
    kb.add(types.InlineKeyboardButton("➕ Yangi mahsulot qo'shish", callback_data="adm_prod_add"))
    for p in prods:
        st = "✅" if p["in_stock"] else "❌"
        kb.add(types.InlineKeyboardButton(f"{st} {p['name']} ({p['price']:,} so'm)", callback_data=f"adm_prod_item_{p['id']}"))
    bot.send_message(uid, "🛍 <b>Mahsulotlar boshqaruvi:</b>", reply_markup=kb)


@bot.callback_query_handler(func=lambda c: c.data == "adm_prod_add" and is_admin(c.from_user.id))
def adm_add_prod_start(call):
    uid = call.from_user.id
    conn = db_connect()
    cats = conn.execute("SELECT id, name_uz FROM categories").fetchall()
    conn.close()
    if not cats:
        bot.answer_callback_query(call.id, "Avval kategoriya qo'shing!", show_alert=True)
        return

    kb = types.InlineKeyboardMarkup(row_width=1)
    for c in cats:
        kb.add(types.InlineKeyboardButton(c["name_uz"], callback_data=f"admcat_{c['id']}"))
    bot.edit_message_text("📂 Qaysi kategoriyaga qo'shamiz?", uid, call.message.message_id, reply_markup=kb)


@bot.callback_query_handler(func=lambda c: c.data.startswith("admcat_") and is_admin(c.from_user.id))
def adm_prod_cat_selected(call):
    uid = call.from_user.id
    temp_data[uid] = {"cat_id": int(call.data.split("_")[1])}
    user_states[uid] = "adm_prod_step1_media"
    bot.delete_message(uid, call.message.message_id)
    bot.send_message(uid, "1️⃣/3 Mahsulotning <b>rasmi</b> yoki <b>videosini</b> yuboring:", reply_markup=admin_cancel_kb())


@bot.message_handler(content_types=["photo", "video"], func=lambda m: user_states.get(m.from_user.id) == "adm_prod_step1_media" and is_admin(m.from_user.id))
def adm_prod_step1_media(message):
    uid = message.from_user.id
    if message.photo:
        temp_data[uid]["media_type"] = "photo"
        temp_data[uid]["media_id"] = message.photo[-1].file_id
    elif message.video:
        temp_data[uid]["media_type"] = "video"
        temp_data[uid]["media_id"] = message.video.file_id

    user_states[uid] = "adm_prod_step2_desc"
    bot.send_message(uid, "2️⃣/3 Mahsulot <b>tavsifini</b> yozing:\n<i>(1-qator mahsulot nomi bo'ladi, qolgan qatorlar tavsifi)</i>", reply_markup=admin_cancel_kb())


@bot.message_handler(func=lambda m: user_states.get(m.from_user.id) == "adm_prod_step2_desc" and m.text not in ADMIN_MENU_BUTTONS and is_admin(m.from_user.id))
def adm_prod_step2_desc(message):
    uid = message.from_user.id
    lines = [l.strip() for l in message.text.strip().split("\n") if l.strip()]
    temp_data[uid]["name"] = lines[0]
    temp_data[uid]["description"] = "\n".join(lines[1:]) if len(lines) > 1 else lines[0]

    user_states[uid] = "adm_prod_step3_price"
    bot.send_message(uid, "3️⃣/3 Mahsulot <b>narxini so'mda</b> kiriting (faqat raqam):\n\nNamuna: <code>650000</code>", reply_markup=admin_cancel_kb())


@bot.message_handler(func=lambda m: user_states.get(m.from_user.id) == "adm_prod_step3_price" and m.text not in ADMIN_MENU_BUTTONS and is_admin(m.from_user.id))
def adm_prod_step3_price(message):
    uid = message.from_user.id
    raw_price = "".join(ch for ch in message.text if ch.isdigit())
    if not raw_price:
        bot.send_message(uid, "❌ Narxni faqat raqamda kiriting (masalan: <code>450000</code>):")
        return

    price = int(raw_price)
    d = temp_data[uid]
    conn = db_connect()
    conn.execute("""
        INSERT INTO products (cat_id, name, description, price, media_type, media_id, in_stock)
        VALUES (?, ?, ?, ?, ?, ?, 1)
    """, (d["cat_id"], d["name"], d["description"], price, d["media_type"], d["media_id"]))
    conn.commit()
    conn.close()

    user_states.pop(uid, None)
    temp_data.pop(uid, None)
    bot.send_message(uid, f"✅ <b>{d['name']}</b> ({price:,} so'm) katalogga qo'shildi!", reply_markup=admin_menu_kb())


@bot.callback_query_handler(func=lambda c: c.data.startswith("adm_prod_item_") and is_admin(c.from_user.id))
def adm_prod_item_panel(call):
    pid = int(call.data.split("_")[3])
    conn = db_connect()
    p = conn.execute("SELECT * FROM products WHERE id=?", (pid,)).fetchone()
    conn.close()
    if not p:
        return

    st = "✅ Sotuvda bor" if p["in_stock"] else "❌ Tugagan"
    kb = types.InlineKeyboardMarkup(row_width=2)
    kb.add(
        types.InlineKeyboardButton("📝 Tavsif/Nom tahrirlash", callback_data=f"pedit_desc_{pid}"),
        types.InlineKeyboardButton("💰 Narxini tahrirlash", callback_data=f"pedit_price_{pid}"),
        types.InlineKeyboardButton("🖼 Rasm/Video almashtirish", callback_data=f"pedit_media_{pid}"),
        types.InlineKeyboardButton("🔄 Bor / Tugagan", callback_data=f"pedit_stock_{pid}"),
        types.InlineKeyboardButton("🗑 O'chirish", callback_data=f"pedit_del_{pid}")
    )
    bot.edit_message_text(
        f"🛍 <b>{p['name']}</b>\n💰 Narxi: <b>{p['price']:,} so'm</b>\n📊 Holati: {st}\n📝 Tavsif:\n{p['description']}",
        call.from_user.id, call.message.message_id, reply_markup=kb
    )


@bot.callback_query_handler(func=lambda c: c.data.startswith("pedit_") and is_admin(c.from_user.id))
def adm_prod_edit_action(call):
    uid = call.from_user.id
    _, field, pid_str = call.data.split("_")
    pid = int(pid_str)

    if field == "stock":
        conn = db_connect()
        row = conn.execute("SELECT in_stock FROM products WHERE id=?", (pid,)).fetchone()
        if row:
            conn.execute("UPDATE products SET in_stock=? WHERE id=?", (0 if row["in_stock"] else 1, pid))
            conn.commit()
        conn.close()
        bot.answer_callback_query(call.id, "✅ Holat yangilandi!")
        call.data = f"adm_prod_item_{pid}"
        adm_prod_item_panel(call)
        return

    if field == "del":
        conn = db_connect()
        conn.execute("DELETE FROM products WHERE id=?", (pid,))
        conn.commit()
        conn.close()
        bot.answer_callback_query(call.id, "🗑 Mahsulot o'chirildi!", show_alert=True)
        bot.delete_message(uid, call.message.message_id)
        return

    temp_data[uid] = {"edit_pid": pid, "edit_field": field}
    user_states[uid] = "adm_prod_edit_apply"
    prompts = {
        "desc": "📝 Yangi nom va tavsifni yozing (1-qator nom, qolgani tavsif):",
        "price": "💰 Yangi narxni so'mda kiriting (masalan: <code>550000</code>):",
        "media": "🖼 Yangi rasm yoki video yuboring:"
    }
    bot.send_message(uid, prompts[field], reply_markup=admin_cancel_kb())


@bot.message_handler(content_types=["text", "photo", "video"], func=lambda m: user_states.get(m.from_user.id) == "adm_prod_edit_apply" and (m.text not in ADMIN_MENU_BUTTONS if m.text else True) and is_admin(m.from_user.id))
def adm_prod_edit_apply(message):
    uid = message.from_user.id
    pid = temp_data[uid]["edit_pid"]
    field = temp_data[uid]["edit_field"]
    conn = db_connect()

    if field == "desc" and message.text:
        lines = [l.strip() for l in message.text.strip().split("\n") if l.strip()]
        name = lines[0]
        desc = "\n".join(lines[1:]) if len(lines) > 1 else lines[0]
        conn.execute("UPDATE products SET name=?, description=? WHERE id=?", (name, desc, pid))
    elif field == "price" and message.text:
        raw_p = "".join(ch for ch in message.text if ch.isdigit())
        if not raw_p:
            conn.close()
            bot.send_message(uid, "❌ Raqam kiriting:")
            return
        conn.execute("UPDATE products SET price=? WHERE id=?", (int(raw_p), pid))
    elif field == "media":
        if message.photo:
            conn.execute("UPDATE products SET media_type='photo', media_id=? WHERE id=?", (message.photo[-1].file_id, pid))
        elif message.video:
            conn.execute("UPDATE products SET media_type='video', media_id=? WHERE id=?", (message.video.file_id, pid))

    conn.commit()
    conn.close()
    user_states.pop(uid, None)
    bot.send_message(uid, "✅ Mahsulot yangilandi!", reply_markup=admin_menu_kb())


# --- 3. ADMINLARNI @USERNAME ORQALI QO'SHISH VA O'CHIRISH ---
@bot.message_handler(func=lambda m: m.text == "👮‍♂️ Adminlar boshqaruvi" and is_admin(m.from_user.id))
def adm_admins_menu(message):
    uid = message.from_user.id
    user_states.pop(uid, None)
    conn = db_connect()
    admins = conn.execute("SELECT user_id, username FROM admins").fetchall()
    conn.close()

    kb = types.InlineKeyboardMarkup(row_width=1)
    kb.add(types.InlineKeyboardButton("➕ @username orqali admin qo'shish", callback_data="adm_add_admin"))
    for a in admins:
        if a["user_id"] not in SUPER_ADMIN_IDS:
            kb.add(types.InlineKeyboardButton(f"❌ O'chirish: @{a['username']} ({a['user_id']})", callback_data=f"adm_del_admin_{a['user_id']}"))
    bot.send_message(uid, "👮‍♂️ <b>Adminlar ro'yxati:</b>", reply_markup=kb)


@bot.callback_query_handler(func=lambda c: c.data == "adm_add_admin" and is_admin(c.from_user.id))
def adm_add_admin_prompt(call):
    uid = call.from_user.id
    user_states[uid] = "adm_wait_admin_username"
    bot.send_message(uid, "👮‍♂️ Yangi adminning <b>@username</b> ini yuboring:\n<i>(Eslatma: U avval botga kirib /start bosgan bo'lishi shart)</i>", reply_markup=admin_cancel_kb())


@bot.message_handler(func=lambda m: user_states.get(m.from_user.id) == "adm_wait_admin_username" and m.text not in ADMIN_MENU_BUTTONS and is_admin(m.from_user.id))
def adm_save_admin_username(message):
    uid = message.from_user.id
    uname = message.text.strip().lstrip("@").lower()
    conn = db_connect()
    user = conn.execute("SELECT user_id FROM users WHERE LOWER(username)=?", (uname,)).fetchone()
    if not user:
        conn.close()
        bot.send_message(
            uid,
            f"⚠️ <b>@{uname}</b> hali botga <code>/start</code> bosmagan!\n\nUnga avval botga kirib <b>/start</b> tugmasini bosishini ayting, keyin yana @username ni yuboring.",
            reply_markup=admin_cancel_kb()
        )
        return

    new_admin_id = user["user_id"]
    conn.execute("INSERT OR REPLACE INTO admins (user_id, username, added_by) VALUES (?, ?, ?)", (new_admin_id, uname, uid))
    conn.commit()
    conn.close()
    user_states.pop(uid, None)

    bot.send_message(uid, f"✅ <b>@{uname}</b> muvaffaqiyatli admin qilib qo'shildi!", reply_markup=admin_menu_kb())
    try:
        bot.send_message(new_admin_id, "🎉 <b>Siz botga Admin etib tayinlandingiz!</b>\n\nAdmin panelni ochish uchun <code>/admin</code> buyrug'ini bosing.", reply_markup=main_menu_kb(new_admin_id))
    except Exception:
        pass


@bot.callback_query_handler(func=lambda c: c.data.startswith("adm_del_admin_") and is_admin(c.from_user.id))
def adm_del_admin(call):
    target_id = int(call.data.split("_")[3])
    conn = db_connect()
    conn.execute("DELETE FROM admins WHERE user_id=?", (target_id,))
    conn.commit()
    conn.close()
    bot.answer_callback_query(call.id, "✅ Admin o'chirildi!")
    bot.delete_message(call.from_user.id, call.message.message_id)


# --- 4. PROMO-KODLAR ---
@bot.message_handler(func=lambda m: m.text == "🎟 Promo-kodlar" and is_admin(m.from_user.id))
def adm_promos(message):
    uid = message.from_user.id
    user_states.pop(uid, None)
    conn = db_connect()
    codes = conn.execute("SELECT code, discount FROM promocodes").fetchall()
    conn.close()

    kb = types.InlineKeyboardMarkup(row_width=1)
    kb.add(types.InlineKeyboardButton("➕ Yangi promo-kod qo'shish", callback_data="adm_promo_add"))
    for c in codes:
        kb.add(types.InlineKeyboardButton(f"🗑 {c['code']} (-{c['discount']}%)", callback_data=f"adm_promo_del_{c['code']}"))
    bot.send_message(uid, "🎟 <b>Promo-kodlar:</b>", reply_markup=kb)


@bot.callback_query_handler(func=lambda c: c.data == "adm_promo_add" and is_admin(c.from_user.id))
def adm_promo_add_prompt(call):
    uid = call.from_user.id
    user_states[uid] = "adm_promo_save"
    bot.send_message(uid, "🎟 Promo-kod va chegirma foizini yozing (masalan: <code>BONUS20 20</code>):", reply_markup=admin_cancel_kb())


@bot.message_handler(func=lambda m: user_states.get(m.from_user.id) == "adm_promo_save" and m.text not in ADMIN_MENU_BUTTONS and is_admin(m.from_user.id))
def adm_promo_save(message):
    uid = message.from_user.id
    try:
        code, disc = message.text.strip().split()
        disc = int(disc)
    except Exception:
        bot.send_message(uid, "❌ Format xato! Namuna: <code>SALE15 15</code>")
        return

    conn = db_connect()
    conn.execute("INSERT OR REPLACE INTO promocodes (code, discount) VALUES (?, ?)", (code.upper(), disc))
    conn.commit()
    conn.close()
    user_states.pop(uid, None)
    bot.send_message(uid, f"✅ Promo-kod yaratildi: <b>{code.upper()}</b> (-{disc}%)", reply_markup=admin_menu_kb())


@bot.callback_query_handler(func=lambda c: c.data.startswith("adm_promo_del_") and is_admin(c.from_user.id))
def adm_promo_del(call):
    code = call.data.split("_")[3]
    conn = db_connect()
    conn.execute("DELETE FROM promocodes WHERE code=?", (code,))
    conn.commit()
    conn.close()
    bot.answer_callback_query(call.id, "🗑 O'chirildi!")
    bot.delete_message(call.from_user.id, call.message.message_id)


# --- 5. BUYURTMALAR ---
@bot.message_handler(func=lambda m: m.text == "📋 Buyurtmalar" and is_admin(m.from_user.id))
def adm_orders(message):
    uid = message.from_user.id
    user_states.pop(uid, None)
    conn = db_connect()
    orders = conn.execute("SELECT * FROM orders ORDER BY id DESC LIMIT 10").fetchall()
    conn.close()
    if not orders:
        bot.send_message(uid, "Buyurtmalar yo'q.")
        return

    for o in orders:
        kb = types.InlineKeyboardMarkup(row_width=3)
        kb.add(
            types.InlineKeyboardButton("✅", callback_data=f"ordst_{o['id']}_confirmed"),
            types.InlineKeyboardButton("🚚", callback_data=f"ordst_{o['id']}_delivered"),
            types.InlineKeyboardButton("❌", callback_data=f"ordst_{o['id']}_cancelled")
        )
        bot.send_message(
            uid,
            f"🆔 <b>#{o['id']}</b> | Holat: <b>{o['status']}</b>\n👤 {o['customer_name']} ({o['tg_username']} | ID: <code>{o['user_id']}</code>)\n📞 {o['phone']}\n📍 {o['address']}\n🛒 {o['items_text']}\n💰 <b>{o['total']:,} so'm</b>",
            reply_markup=kb
        )


@bot.callback_query_handler(func=lambda c: c.data.startswith("ordst_") and is_admin(c.from_user.id))
def cb_order_status(call):
    _, oid_str, new_status = call.data.split("_")
    oid = int(oid_str)
    conn = db_connect()
    order = conn.execute("SELECT user_id FROM orders WHERE id=?", (oid,)).fetchone()
    conn.execute("UPDATE orders SET status=? WHERE id=?", (new_status, oid))
    conn.commit()
    conn.close()

    bot.answer_callback_query(call.id, f"Status: {new_status}")
    if order:
        try:
            bot.send_message(order["user_id"], f"🔔 <b>#{oid}</b> — {t(order['user_id'], f'status_{new_status}')}")
        except Exception:
            pass


# --- 6. GMAIL SOZLAMALARI ---
@bot.message_handler(func=lambda m: m.text == "📧 Gmail sozlamalari" and is_admin(m.from_user.id))
def adm_gmail_settings(message):
    uid = message.from_user.id
    user_states.pop(uid, None)
    rec = get_setting("receiver_email")
    st_text = "✅ Yoqilgan" if get_setting("gmail_enabled", "1") == "1" else "❌ O'chirilgan"
    kb = types.InlineKeyboardMarkup(row_width=1)
    kb.add(
        types.InlineKeyboardButton("✏️ Gmail manzilni o'zgartirish", callback_data="gm_change"),
        types.InlineKeyboardButton("🔄 Yoqish / O'chirish", callback_data="gm_toggle"),
        types.InlineKeyboardButton("📨 Test xabar yuborish", callback_data="gm_test")
    )
    bot.send_message(
        uid,
        f"📧 <b>Gmail sozlamalari:</b>\n\n📬 Hozirgi Gmail: <code>{rec}</code>\n🔌 Holati: <b>{st_text}</b>",
        reply_markup=kb
    )


@bot.callback_query_handler(func=lambda c: c.data.startswith("gm_") and is_admin(c.from_user.id))
def cb_gmail_actions(call):
    uid = call.from_user.id
    act = call.data.split("_")[1]
    if act == "toggle":
        set_setting("gmail_enabled", "0" if get_setting("gmail_enabled", "1") == "1" else "1")
        bot.answer_callback_query(call.id, "✅ Holat o'zgardi")
        adm_gmail_settings(call.message)
    elif act == "change":
        user_states[uid] = "adm_set_gmail"
        bot.send_message(uid, "✏️ Yangi Gmail manzilini yozing (masalan: <code>yangi@gmail.com</code>):", reply_markup=admin_cancel_kb())
    elif act == "test":
        bot.answer_callback_query(call.id, "⏳ Yuborilmoqda...")
        send_gmail_no_password(
            "Test xabar — Telegram Do'kon Boti",
            {"Holat": "Muvaffaqiyatli ulandi!", "Vaqt": datetime.now().strftime("%Y-%m-%d %H:%M")},
            notify_admin_id=uid
        )


@bot.message_handler(func=lambda m: user_states.get(m.from_user.id) == "adm_set_gmail" and m.text not in ADMIN_MENU_BUTTONS and is_admin(m.from_user.id))
def adm_save_gmail(message):
    uid = message.from_user.id
    new_email = message.text.strip()
    if "@" not in new_email or "." not in new_email:
        bot.send_message(uid, "❌ To'g'ri email manzil kiriting (masalan: <code>example@gmail.com</code>):")
        return

    set_setting("receiver_email", new_email)
    user_states.pop(uid, None)
    bot.send_message(uid, f"✅ Yangi Gmail saqlandi: <code>{new_email}</code>\n⏳ Sinov xabari yuborilmoqda...", reply_markup=admin_menu_kb())
    send_gmail_no_password(
        "Yangi Gmail ulandi — Telegram Do'kon Boti",
        {"Holat": "Yangi pochta muvaffaqiyatli bog'landi!", "Vaqt": datetime.now().strftime("%Y-%m-%d %H:%M")},
        notify_admin_id=uid
    )


# --- 7. TILLAR, ALOQA, RASSILKA, STATISTIKA ---
@bot.message_handler(func=lambda m: m.text == "🌐 Tillar boshqaruvi" and is_admin(m.from_user.id))
def adm_langs(message):
    uid = message.from_user.id
    user_states.pop(uid, None)
    active = get_setting("active_langs", "uz,ru,en,kz,tj").split(",")
    kb = types.InlineKeyboardMarkup(row_width=2)
    for code, label in LANG_NAMES.items():
        mark = "✅" if code in active else "❌"
        kb.add(types.InlineKeyboardButton(f"{mark} {label}", callback_data=f"toglang_{code}"))
    bot.send_message(uid, "Faol tillarni tanlang:", reply_markup=kb)


@bot.callback_query_handler(func=lambda c: c.data.startswith("toglang_") and is_admin(c.from_user.id))
def cb_toggle_lang(call):
    code = call.data.split("_")[1]
    active = [x for x in get_setting("active_langs", "uz,ru,en,kz,tj").split(",") if x]
    if code in active and len(active) > 1:
        active.remove(code)
    elif code not in active:
        active.append(code)
    set_setting("active_langs", ",".join(active))
    bot.answer_callback_query(call.id, "✅ Yangilandi")
    adm_langs(call.message)


@bot.message_handler(func=lambda m: m.text == "☎️ Aloqa matni" and is_admin(m.from_user.id))
def adm_edit_info_prompt(message):
    uid = message.from_user.id
    user_states[uid] = "adm_save_info"
    bot.send_message(uid, f"Hozirgi matn:\n\n{get_setting('shop_info')}\n\n✏️ Yangi aloqa matnini yuboring:", reply_markup=admin_cancel_kb())


@bot.message_handler(func=lambda m: user_states.get(m.from_user.id) == "adm_save_info" and m.text not in ADMIN_MENU_BUTTONS and is_admin(m.from_user.id))
def adm_save_info(message):
    uid = message.from_user.id
    set_setting("shop_info", message.text)
    user_states.pop(uid, None)
    bot.send_message(uid, "✅ Aloqa ma'lumotlari yangilandi!", reply_markup=admin_menu_kb())


@bot.message_handler(func=lambda m: m.text == "📢 Rassilka" and is_admin(m.from_user.id))
def adm_broadcast_ask(message):
    uid = message.from_user.id
    user_states[uid] = "adm_broadcast"
    bot.send_message(uid, "📢 Barcha foydalanuvchilarga yuboriladigan matn, rasm yoki videoni yuboring:\n<i>(Bekor qilish uchun pastdagi tugmani bosing)</i>", reply_markup=admin_cancel_kb())


@bot.message_handler(
    content_types=["text", "photo", "video"],
    func=lambda m: user_states.get(m.from_user.id) == "adm_broadcast" and (m.text not in ADMIN_MENU_BUTTONS if m.text else True) and is_admin(m.from_user.id)
)
def adm_broadcast_send(message):
    uid = message.from_user.id
    user_states.pop(uid, None)
    conn = db_connect()
    users = conn.execute("SELECT user_id FROM users").fetchall()
    conn.close()

    sent = 0
    for u in users:
        try:
            bot.copy_message(u["user_id"], uid, message.message_id)
            sent += 1
            time.sleep(0.05)
        except Exception:
            pass
    bot.send_message(uid, f"✅ Rassilka yakunlandi. Yuborildi: <b>{sent}</b> ta foydalanuvchiga.", reply_markup=admin_menu_kb())


@bot.message_handler(func=lambda m: m.text == "📊 Statistika" and is_admin(m.from_user.id))
def adm_stats(message):
    uid = message.from_user.id
    user_states.pop(uid, None)
    conn = db_connect()
    u_cnt = conn.execute("SELECT COUNT(*) as c FROM users").fetchone()["c"]
    p_cnt = conn.execute("SELECT COUNT(*) as c FROM products").fetchone()["c"]
    o_cnt = conn.execute("SELECT COUNT(*) as c FROM orders").fetchone()["c"]
    rev = conn.execute("SELECT COALESCE(SUM(total), 0) as s FROM orders WHERE status != 'cancelled'").fetchone()["s"]
    conn.close()

    kb = types.InlineKeyboardMarkup()
    kb.add(types.InlineKeyboardButton("📥 Buyurtmalarni Excel (CSV) yuklash", callback_data="export_csv"))

    bot.send_message(
        uid,
        f"📊 <b>BOT STATISTIKASI</b>\n"
        f"━━━━━━━━━━━━━━━\n"
        f"👥 Foydalanuvchilar: <b>{u_cnt}</b> ta\n"
        f"🛍 Mahsulotlar soni: <b>{p_cnt}</b> ta\n"
        f"📦 Jami buyurtmalar: <b>{o_cnt}</b> ta\n"
        f"💰 Umumiy savdo: <b>{rev:,} so'm</b>",
        reply_markup=kb
    )


@bot.callback_query_handler(func=lambda c: c.data == "export_csv" and is_admin(c.from_user.id))
def cb_export_csv(call):
    uid = call.from_user.id
    conn = db_connect()
    rows = conn.execute("SELECT id, created_at, customer_name, tg_username, user_id, phone, address, items_text, total, status FROM orders").fetchall()
    conn.close()

    if not rows:
        bot.answer_callback_query(call.id, "Buyurtmalar mavjud emas!", show_alert=True)
        return

    sio = StringIO()
    writer = csv.writer(sio)
    writer.writerow(["ID", "Sana", "Mijoz Ismi", "Telegram Username", "Telegram ID", "Telefon", "Manzil", "Tovarlar", "Jami (so'm)", "Holat"])
    for r in rows:
        writer.writerow([r["id"], r["created_at"], r["customer_name"], r["tg_username"], r["user_id"], r["phone"], r["address"], r["items_text"].replace("\n", " | "), r["total"], r["status"]])

    bio = BytesIO(sio.getvalue().encode("utf-8-sig"))
    bio.name = f"buyurtmalar_{datetime.now().strftime('%Y%m%d')}.csv"
    bot.answer_callback_query(call.id)
    bot.send_document(uid, bio, caption="📊 Barcha buyurtmalar hisoboti (Excel)")


# ================= USER MENYU: KATALOG, MAHSULOTLAR VA WISHLIST =================
@bot.message_handler(func=lambda m: m.text in [TEXTS[l]["btn_lang"] for l in TEXTS])
def handle_lang_btn(message):
    bot.send_message(message.from_user.id, t(message.from_user.id, "choose_lang"), reply_markup=lang_inline_kb())


@bot.message_handler(func=lambda m: m.text in [TEXTS[l]["btn_info"] for l in TEXTS])
def handle_info_btn(message):
    uid = message.from_user.id
    lang = get_user_lang(uid)
    raw_info = get_setting("shop_info")
    bot.send_message(uid, auto_tr(raw_info, lang))


def get_cat_display_name(cat_row, lang):
    if lang == "ru" and cat_row["name_ru"] and cat_row["name_ru"] != cat_row["name_uz"]:
        return cat_row["name_ru"]
    if lang == "en" and cat_row["name_en"] and cat_row["name_en"] != cat_row["name_uz"]:
        return cat_row["name_en"]
    return auto_tr(cat_row["name_uz"], lang)


@bot.message_handler(func=lambda m: m.text in [TEXTS[l]["btn_catalog"] for l in TEXTS])
def handle_catalog(message):
    uid = message.from_user.id
    lang = get_user_lang(uid)

    conn = db_connect()
    cats = conn.execute("SELECT id, name_uz, name_ru, name_en FROM categories").fetchall()
    conn.close()

    if not cats:
        bot.send_message(uid, t(uid, "no_cats"))
        return

    kb = types.InlineKeyboardMarkup(row_width=1)
    for c in cats:
        cname = get_cat_display_name(c, lang)
        kb.add(types.InlineKeyboardButton(f"▫️ {cname}", callback_data=f"cat_{c['id']}"))
    bot.send_message(uid, t(uid, "choose_cat"), reply_markup=kb)


@bot.callback_query_handler(func=lambda c: c.data.startswith("cat_"))
def cb_show_category_products(call):
    uid = call.from_user.id
    lang = get_user_lang(uid)
    cat_id = int(call.data.split("_")[1])
    conn = db_connect()
    products = conn.execute("SELECT id, name FROM products WHERE cat_id=? AND in_stock=1", (cat_id,)).fetchall()
    conn.close()

    if not products:
        bot.answer_callback_query(call.id, t(uid, "no_products"), show_alert=True)
        return

    kb = types.InlineKeyboardMarkup(row_width=1)
    for p in products:
        pname = auto_tr(p["name"], lang)
        kb.add(types.InlineKeyboardButton(f"✨ {pname}", callback_data=f"prod_{p['id']}"))
    kb.add(types.InlineKeyboardButton(t(uid, "btn_back"), callback_data="back_cats"))

    try:
        bot.edit_message_text(t(uid, "choose_cat"), uid, call.message.message_id, reply_markup=kb)
    except Exception:
        bot.delete_message(uid, call.message.message_id)
        bot.send_message(uid, t(uid, "choose_cat"), reply_markup=kb)


@bot.callback_query_handler(func=lambda c: c.data == "back_cats")
def cb_back_cats(call):
    uid = call.from_user.id
    lang = get_user_lang(uid)
    conn = db_connect()
    cats = conn.execute("SELECT id, name_uz, name_ru, name_en FROM categories").fetchall()
    conn.close()
    kb = types.InlineKeyboardMarkup(row_width=1)
    for c in cats:
        cname = get_cat_display_name(c, lang)
        kb.add(types.InlineKeyboardButton(f"▫️ {cname}", callback_data=f"cat_{c['id']}"))
    bot.edit_message_text(t(uid, "choose_cat"), uid, call.message.message_id, reply_markup=kb)


def build_product_keyboard(uid, prod):
    pid = prod["id"]
    liked = is_in_wishlist(uid, pid)
    wish_label = t(uid, "wish_added") if liked else t(uid, "wish_add")

    kb = types.InlineKeyboardMarkup(row_width=1)
    kb.add(types.InlineKeyboardButton(t(uid, "price_btn", price=prod["price"]), callback_data=f"priceclick_{pid}"))
    kb.add(types.InlineKeyboardButton(wish_label, callback_data=f"togwish_{pid}"))
    kb.add(types.InlineKeyboardButton(t(uid, "btn_back"), callback_data=f"cat_{prod['cat_id']}"))
    return kb


@bot.callback_query_handler(func=lambda c: c.data.startswith("prod_"))
def cb_show_product(call):
    uid = call.from_user.id
    lang = get_user_lang(uid)
    pid = int(call.data.split("_")[1])

    conn = db_connect()
    prod = conn.execute("SELECT * FROM products WHERE id=?", (pid,)).fetchone()
    conn.close()

    if not prod:
        bot.answer_callback_query(call.id, "Topilmadi!")
        return

    pname = auto_tr(prod["name"], lang)
    pdesc = auto_tr(prod["description"], lang)

    caption = (
        f"✨ <b>{pname}</b>\n"
        f"━━━━━━━━━━━━━━━\n"
        f"{pdesc}"
    )
    kb = build_product_keyboard(uid, prod)

    bot.delete_message(uid, call.message.message_id)
    if prod["media_type"] == "photo" and prod["media_id"]:
        bot.send_photo(uid, prod["media_id"], caption=caption, reply_markup=kb)
    elif prod["media_type"] == "video" and prod["media_id"]:
        bot.send_video(uid, prod["media_id"], caption=caption, reply_markup=kb)
    else:
        bot.send_message(uid, caption, reply_markup=kb)


@bot.callback_query_handler(func=lambda c: c.data.startswith("togwish_"))
def cb_toggle_wishlist(call):
    uid = call.from_user.id
    pid = int(call.data.split("_")[1])

    conn = db_connect()
    prod = conn.execute("SELECT * FROM products WHERE id=?", (pid,)).fetchone()
    if not prod:
        conn.close()
        return

    exists = conn.execute("SELECT id FROM wishlist WHERE user_id=? AND product_id=?", (uid, pid)).fetchone()
    if exists:
        conn.execute("DELETE FROM wishlist WHERE id=?", (exists["id"],))
        conn.commit()
        conn.close()
        bot.answer_callback_query(call.id, t(uid, "wish_toast_rem"))
    else:
        conn.execute("INSERT OR IGNORE INTO wishlist (user_id, product_id) VALUES (?, ?)", (uid, pid))
        conn.commit()
        conn.close()
        bot.answer_callback_query(call.id, t(uid, "wish_toast_add"))

    kb = build_product_keyboard(uid, prod)
    try:
        bot.edit_message_reply_markup(uid, call.message.message_id, reply_markup=kb)
    except Exception:
        pass


@bot.message_handler(func=lambda m: m.text in [TEXTS[l]["btn_wishlist"] for l in TEXTS])
def handle_wishlist_menu(message):
    uid = message.from_user.id
    lang = get_user_lang(uid)
    conn = db_connect()
    items = conn.execute("""
        SELECT p.id, p.name
        FROM wishlist w JOIN products p ON w.product_id = p.id
        WHERE w.user_id=? AND p.in_stock=1
        ORDER BY w.id DESC
    """, (uid,)).fetchall()
    conn.close()

    if not items:
        bot.send_message(uid, t(uid, "wish_empty"))
        return

    kb = types.InlineKeyboardMarkup(row_width=2)
    for it in items:
        pname = auto_tr(it["name"], lang)
        kb.add(
            types.InlineKeyboardButton(f"✨ {pname}", callback_data=f"prod_{it['id']}"),
            types.InlineKeyboardButton("🗑", callback_data=f"delwish_{it['id']}")
        )
    bot.send_message(uid, t(uid, "wish_title"), reply_markup=kb)


@bot.callback_query_handler(func=lambda c: c.data.startswith("delwish_"))
def cb_delete_from_wishlist(call):
    uid = call.from_user.id
    lang = get_user_lang(uid)
    pid = int(call.data.split("_")[1])
    conn = db_connect()
    conn.execute("DELETE FROM wishlist WHERE user_id=? AND product_id=?", (uid, pid))
    items = conn.execute("""
        SELECT p.id, p.name
        FROM wishlist w JOIN products p ON w.product_id = p.id
        WHERE w.user_id=? AND p.in_stock=1
        ORDER BY w.id DESC
    """, (uid,)).fetchall()
    conn.close()

    bot.answer_callback_query(call.id, t(uid, "wish_toast_rem"))
    if not items:
        bot.edit_message_text(t(uid, "wish_empty"), uid, call.message.message_id)
        return

    kb = types.InlineKeyboardMarkup(row_width=2)
    for it in items:
        pname = auto_tr(it["name"], lang)
        kb.add(
            types.InlineKeyboardButton(f"✨ {pname}", callback_data=f"prod_{it['id']}"),
            types.InlineKeyboardButton("🗑", callback_data=f"delwish_{it['id']}")
        )
    bot.edit_message_reply_markup(uid, call.message.message_id, reply_markup=kb)


@bot.callback_query_handler(func=lambda c: c.data.startswith("priceclick_"))
def cb_price_clicked(call):
    uid = call.from_user.id
    lang = get_user_lang(uid)
    pid = int(call.data.split("_")[1])

    conn = db_connect()
    prod = conn.execute("SELECT id, name, price FROM products WHERE id=?", (pid,)).fetchone()
    conn.close()
    if not prod:
        return

    pname = auto_tr(prod["name"], lang)
    kb = types.InlineKeyboardMarkup(row_width=1)
    kb.add(
        types.InlineKeyboardButton(t(uid, "btn_add_cart"), callback_data=f"addcart_{pid}"),
        types.InlineKeyboardButton(t(uid, "btn_buy_now"), callback_data=f"buynow_{pid}"),
        types.InlineKeyboardButton(t(uid, "btn_back"), callback_data=f"prod_{pid}")
    )
    bot.answer_callback_query(call.id)
    bot.send_message(uid, t(uid, "action_prompt", name=pname, price=prod["price"]), reply_markup=kb)


@bot.callback_query_handler(func=lambda c: c.data.startswith("addcart_"))
def cb_add_to_cart(call):
    uid = call.from_user.id
    lang = get_user_lang(uid)
    pid = int(call.data.split("_")[1])

    conn = db_connect()
    prod = conn.execute("SELECT name, price FROM products WHERE id=?", (pid,)).fetchone()
    if not prod:
        conn.close()
        return

    existing = conn.execute("SELECT id, qty FROM cart WHERE user_id=? AND product_id=?", (uid, pid)).fetchone()
    if existing:
        conn.execute("UPDATE cart SET qty=? WHERE id=?", (existing["qty"] + 1, existing["id"]))
    else:
        conn.execute("INSERT INTO cart (user_id, product_id, price, qty) VALUES (?, ?, ?, 1)", (uid, pid, prod["price"]))
    conn.commit()
    conn.close()

    pname = auto_tr(prod["name"], lang)
    bot.answer_callback_query(call.id, t(uid, "added_to_cart", name=pname), show_alert=True)
    bot.delete_message(uid, call.message.message_id)


@bot.callback_query_handler(func=lambda c: c.data.startswith("buynow_"))
def cb_buy_now(call):
    uid = call.from_user.id
    pid = int(call.data.split("_")[1])

    conn = db_connect()
    prod = conn.execute("SELECT name, price FROM products WHERE id=?", (pid,)).fetchone()
    conn.close()
    if not prod:
        return

    temp_data[uid] = {
        "direct_item": {"name": prod["name"], "price": prod["price"], "qty": 1},
        "discount": 0
    }
    user_states[uid] = "order_promo"

    kb = types.ReplyKeyboardMarkup(resize_keyboard=True)
    kb.add(types.KeyboardButton(t(uid, "btn_skip")), types.KeyboardButton(t(uid, "btn_cancel")))
    bot.delete_message(uid, call.message.message_id)
    bot.send_message(uid, t(uid, "ask_promo"), reply_markup=kb)


# ================= SAVAT (CART) =================
@bot.message_handler(func=lambda m: m.text in [TEXTS[l]["btn_cart"] for l in TEXTS])
def handle_cart(message):
    show_cart(message.from_user.id)


def show_cart(uid, edit_msg_id=None):
    lang = get_user_lang(uid)
    conn = db_connect()
    items = conn.execute("""
        SELECT c.id, p.name, c.price, c.qty
        FROM cart c JOIN products p ON c.product_id = p.id
        WHERE c.user_id=?
    """, (uid,)).fetchall()
    conn.close()

    if not items:
        if edit_msg_id:
            bot.edit_message_text(t(uid, "cart_empty"), uid, edit_msg_id)
        else:
            bot.send_message(uid, t(uid, "cart_empty"))
        return

    text = t(uid, "cart_title")
    total = 0
    kb = types.InlineKeyboardMarkup(row_width=3)

    for idx, item in enumerate(items, 1):
        sub = item["price"] * item["qty"]
        total += sub
        pname = auto_tr(item["name"], lang)
        text += f"🔹 <b>{pname}</b>\n     {item['qty']} × {item['price']:,} = <b>{sub:,} so'm</b>\n"
        kb.add(
            types.InlineKeyboardButton("➖", callback_data=f"cqty_dec_{item['id']}"),
            types.InlineKeyboardButton(f"{pname[:14]} ({item['qty']})", callback_data="noop"),
            types.InlineKeyboardButton("➕", callback_data=f"cqty_inc_{item['id']}")
        )

    text += "━━━━━━━━━━━━━━━\n" + t(uid, "total", total=total)
    kb.add(types.InlineKeyboardButton(t(uid, "btn_checkout"), callback_data="checkout_start"))
    kb.add(types.InlineKeyboardButton(t(uid, "btn_clear_cart"), callback_data="cart_clear"))

    if edit_msg_id:
        bot.edit_message_text(text, uid, edit_msg_id, reply_markup=kb)
    else:
        bot.send_message(uid, text, reply_markup=kb)


@bot.callback_query_handler(func=lambda c: c.data.startswith("cqty_"))
def cb_cart_qty(call):
    uid = call.from_user.id
    _, action, cid = call.data.split("_")
    cid = int(cid)
    conn = db_connect()
    row = conn.execute("SELECT qty FROM cart WHERE id=? AND user_id=?", (cid, uid)).fetchone()
    if row:
        if action == "inc":
            conn.execute("UPDATE cart SET qty=? WHERE id=?", (row["qty"] + 1, cid))
        elif action == "dec":
            if row["qty"] > 1:
                conn.execute("UPDATE cart SET qty=? WHERE id=?", (row["qty"] - 1, cid))
            else:
                conn.execute("DELETE FROM cart WHERE id=?", (cid,))
        conn.commit()
    conn.close()
    bot.answer_callback_query(call.id)
    show_cart(uid, call.message.message_id)


@bot.callback_query_handler(func=lambda c: c.data == "cart_clear")
def cb_cart_clear(call):
    uid = call.from_user.id
    conn = db_connect()
    conn.execute("DELETE FROM cart WHERE user_id=?", (uid,))
    conn.commit()
    conn.close()
    bot.answer_callback_query(call.id, t(uid, "cart_cleared"))
    bot.edit_message_text(t(uid, "cart_empty"), uid, call.message.message_id)


# ================= BUYURTMA RASMIYLASHTIRISH =================
@bot.callback_query_handler(func=lambda c: c.data == "checkout_start")
def cb_checkout_start(call):
    uid = call.from_user.id
    temp_data[uid] = {"discount": 0}
    user_states[uid] = "order_promo"
    kb = types.ReplyKeyboardMarkup(resize_keyboard=True)
    kb.add(types.KeyboardButton(t(uid, "btn_skip")), types.KeyboardButton(t(uid, "btn_cancel")))
    bot.delete_message(uid, call.message.message_id)
    bot.send_message(uid, t(uid, "ask_promo"), reply_markup=kb)


@bot.message_handler(func=lambda m: user_states.get(m.from_user.id) == "order_promo")
def step_order_promo(message):
    uid = message.from_user.id
    txt = message.text.strip()
    if txt not in [TEXTS[l]["btn_skip"] for l in TEXTS]:
        conn = db_connect()
        row = conn.execute("SELECT discount FROM promocodes WHERE UPPER(code)=UPPER(?)", (txt,)).fetchone()
        conn.close()
        if row:
            temp_data[uid]["discount"] = row["discount"]
            bot.send_message(uid, t(uid, "promo_applied", disc=row["discount"]))
        else:
            bot.send_message(uid, t(uid, "promo_invalid"))

    user_states[uid] = "order_name"
    kb = types.ReplyKeyboardMarkup(resize_keyboard=True)
    kb.add(types.KeyboardButton(t(uid, "btn_cancel")))
    bot.send_message(uid, t(uid, "ask_name"), reply_markup=kb)


@bot.message_handler(func=lambda m: user_states.get(m.from_user.id) == "order_name")
def step_order_name(message):
    uid = message.from_user.id
    temp_data[uid]["name"] = message.text.strip()
    user_states[uid] = "order_phone"

    kb = types.ReplyKeyboardMarkup(resize_keyboard=True)
    kb.add(types.KeyboardButton(t(uid, "btn_share_phone"), request_contact=True))
    kb.add(types.KeyboardButton(t(uid, "btn_cancel")))
    bot.send_message(uid, t(uid, "ask_phone"), reply_markup=kb)


@bot.message_handler(content_types=["contact", "text"], func=lambda m: user_states.get(m.from_user.id) == "order_phone")
def step_order_phone(message):
    uid = message.from_user.id
    phone = message.contact.phone_number if message.contact else message.text.strip()
    temp_data[uid]["phone"] = phone
    user_states[uid] = "order_address"

    kb = types.ReplyKeyboardMarkup(resize_keyboard=True)
    kb.add(types.KeyboardButton(t(uid, "btn_share_loc"), request_location=True))
    kb.add(types.KeyboardButton(t(uid, "btn_cancel")))
    bot.send_message(uid, t(uid, "ask_address"), reply_markup=kb)


@bot.message_handler(content_types=["location", "text"], func=lambda m: user_states.get(m.from_user.id) == "order_address")
def step_order_finish(message):
    uid = message.from_user.id
    if message.location:
        addr = f"https://maps.google.com/?q={message.location.latitude},{message.location.longitude}"
    else:
        addr = message.text.strip()

    data = temp_data.get(uid, {})
    lang = get_user_lang(uid)

    conn = db_connect()
    if "direct_item" in data:
        items = [data["direct_item"]]
    else:
        rows = conn.execute("""
            SELECT p.name, c.price, c.qty
            FROM cart c JOIN products p ON c.product_id = p.id
            WHERE c.user_id=?
        """, (uid,)).fetchall()
        items = [dict(r) for r in rows]

    if not items:
        conn.close()
        user_states.pop(uid, None)
        bot.send_message(uid, t(uid, "cart_empty"), reply_markup=main_menu_kb(uid))
        return

    raw_total = 0
    lines_tg = []
    for idx, it in enumerate(items, 1):
        sub = it["price"] * it["qty"]
        raw_total += sub
        lines_tg.append(f"{idx}. {it['name']} — {it['qty']} × {it['price']:,} = {sub:,} so'm")

    disc = data.get("discount", 0)
    total = int(raw_total * (100 - disc) / 100) if disc > 0 else raw_total
    items_str = "\n".join(lines_tg)
    if disc > 0:
        items_str += f"\n🎟 Promo-kod chegirmasi: -{disc}%"

    tg_full_name = message.from_user.full_name or "Noma'lum"
    tg_username = f"@{message.from_user.username}" if message.from_user.username else "Mavjud emas"
    tg_profile_link = f"<a href='tg://user?id={uid}'>{tg_full_name}</a>"
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M")

    cur = conn.execute("""
        INSERT INTO orders (user_id, tg_name, tg_username, customer_name, phone, address, items_text, total, lang, status, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'new', ?)
    """, (uid, tg_full_name, tg_username, data.get("name"), data.get("phone"), addr, items_str, total, lang, now_str))
    oid = cur.lastrowid

    if "direct_item" not in data:
        conn.execute("DELETE FROM cart WHERE user_id=?", (uid,))
    conn.commit()
    conn.close()

    user_states.pop(uid, None)
    temp_data.pop(uid, None)

    bot.send_message(uid, t(uid, "order_success", oid=oid, total=total), reply_markup=main_menu_kb(uid))

    admin_msg = (
        f"🆕 <b>YANGI BUYURTMA #{oid}</b>\n"
        f"━━━━━━━━━━━━━━━\n"
        f"👤 <b>Mijoz ismi:</b> {data.get('name')}\n"
        f"🆔 <b>Telegram profil:</b> {tg_profile_link}\n"
        f"🔗 <b>Username:</b> {tg_username}\n"
        f"🔢 <b>Telegram ID:</b> <code>{uid}</code>\n"
        f"📞 <b>Telefon:</b> <code>{data.get('phone')}</code>\n"
        f"🌐 <b>Til:</b> {LANG_NAMES.get(lang, lang)}\n"
        f"📍 <b>Manzil:</b> {addr}\n"
        f"━━━━━━━━━━━━━━━\n"
        f"🛒 <b>Buyurtma tarkibi:</b>\n{items_str}\n\n"
        f"💰 <b>JAMI SUMMA: {total:,} so'm</b>"
    )
    admin_kb = types.InlineKeyboardMarkup(row_width=2)
    admin_kb.add(
        types.InlineKeyboardButton("✅ Tasdiqlash", callback_data=f"ordst_{oid}_confirmed"),
        types.InlineKeyboardButton("🚚 Yetkazildi", callback_data=f"ordst_{oid}_delivered"),
        types.InlineKeyboardButton("❌ Bekor qilish", callback_data=f"ordst_{oid}_cancelled")
    )
    for aid in get_all_admin_ids():
        try:
            bot.send_message(aid, admin_msg, reply_markup=admin_kb)
        except Exception:
            pass

    send_gmail_no_password(
        f"Yangi buyurtma #{oid} — {total:,} so'm ({tg_username})",
        {
            "Buyurtma raqami": f"#{oid}",
            "Sana": now_str,
            "Mijoz ismi": data.get("name"),
            "Telegram profil": tg_full_name,
            "Telegram Username": tg_username,
            "Telegram ID": str(uid),
            "Telefon raqam": data.get("phone"),
            "Mijoz tili": LANG_NAMES.get(lang, lang),
            "Manzil": addr,
            "Buyurtma tarkibi": items_str.replace("\n", " | "),
            "Jami summa": f"{total:,} so'm"
        }
    )


# ================= BUYURTMALARIM, QIDIRUV VA INLINE MODE =================
@bot.message_handler(func=lambda m: m.text in [TEXTS[l]["btn_orders"] for l in TEXTS])
def handle_my_orders(message):
    uid = message.from_user.id
    conn = db_connect()
    orders = conn.execute("SELECT id, items_text, total, status, created_at FROM orders WHERE user_id=? ORDER BY id DESC LIMIT 10", (uid,)).fetchall()
    conn.close()

    if not orders:
        bot.send_message(uid, t(uid, "no_orders"))
        return

    text = t(uid, "your_orders")
    for o in orders:
        st_label = t(uid, f"status_{o['status']}")
        text += f"🆔 <b>#{o['id']}</b> ({o['created_at']}) — {st_label}\n{o['items_text']}\n💰 <b>{o['total']:,} so'm</b>\n━━━━━━━━━━━━━━━\n"
    bot.send_message(uid, text)


@bot.message_handler(func=lambda m: m.text in [TEXTS[l]["btn_search"] for l in TEXTS])
def handle_search_prompt(message):
    uid = message.from_user.id
    user_states[uid] = "searching"
    bot.send_message(uid, t(uid, "search_prompt"))


@bot.message_handler(func=lambda m: user_states.get(m.from_user.id) == "searching")
def handle_search_query(message):
    uid = message.from_user.id
    lang = get_user_lang(uid)
    user_states.pop(uid, None)
    q = f"%{message.text.strip()}%"
    conn = db_connect()
    prods = conn.execute("SELECT id, name FROM products WHERE name LIKE ? AND in_stock=1", (q,)).fetchall()
    conn.close()

    if not prods:
        bot.send_message(uid, t(uid, "search_not_found"), reply_markup=main_menu_kb(uid))
        return

    kb = types.InlineKeyboardMarkup(row_width=1)
    for p in prods:
        pname = auto_tr(p["name"], lang)
        kb.add(types.InlineKeyboardButton(f"✨ {pname}", callback_data=f"prod_{p['id']}"))
    bot.send_message(uid, f"🔍 <b>{message.text}</b>:", reply_markup=kb)


@bot.inline_handler(func=lambda query: True)
def inline_search(inline_query):
    q = f"%{inline_query.query.strip()}%"
    conn = db_connect()
    prods = conn.execute("SELECT id, name, description, price FROM products WHERE name LIKE ? AND in_stock=1 LIMIT 15", (q,)).fetchall()
    conn.close()

    results = []
    for p in prods:
        results.append(types.InlineQueryResultArticle(
            id=str(p["id"]),
            title=p["name"],
            description=p["description"][:60],
            input_message_content=types.InputTextMessageContent(
                f"✨ <b>{p['name']}</b>\n\n{p['description']}\n\n💰 Narxi: <b>{p['price']:,} so'm</b>",
                parse_mode="HTML"
            )
        ))
    bot.answer_inline_query(inline_query.id, results, cache_time=10)


# ================= FLASK WEBHOOK ROUTES =================
init_db()

if WEBHOOK_URL and BOT_TOKEN:
    try:
        bot.remove_webhook()
        time.sleep(0.5)
        bot.set_webhook(url=f"{WEBHOOK_URL}/{BOT_TOKEN}")
        print(f"Webhook ulandi: {WEBHOOK_URL}/{BOT_TOKEN}")
    except Exception as e:
        print(f"[WEBHOOK XATOLIK]: {e}")


@app.route("/", methods=["GET"])
def index():
    return "Bot is running via Webhook!", 200


@app.route(f"/{BOT_TOKEN}", methods=["POST"])
def webhook_handler():
    if request.headers.get("content-type") == "application/json":
        json_string = request.get_data().decode("utf-8")
        update = telebot.types.Update.de_json(json_string)
        bot.process_new_updates([update])
        return "OK", 200
    return "Forbidden", 403


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)
