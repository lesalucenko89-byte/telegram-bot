#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Telegram бот для анонимных сообщений
Автор: @your_bot
"""

import asyncio
import logging
from aiogram import Bot, Dispatcher, types
from aiogram.filters import Command, CommandObject
from aiogram.types import Message, InlineKeyboardMarkup, InlineKeyboardButton, CallbackQuery, LinkPreviewOptions
from aiogram.utils.keyboard import InlineKeyboardBuilder
import sqlite3
import secrets
import string
import json
import os
from datetime import datetime, timedelta

# Настройка логирования
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Токен вашего бота (из переменной окружения или напрямую)
# Для хостинга установите переменную окружения BOT_TOKEN
API_TOKEN = os.getenv('BOT_TOKEN', '8434619215:AAEQG1MdCKv2ttDZNWYkeP83RPXWyBbyO-c')

# ID группы для контроля (логирование сообщений)
# Чтобы получить ID группы, добавьте бота @userinfobot в группу и отправьте любое сообщение
CONTROL_GROUP_ID = -4927674020  # ID группы из веб-версии Telegram

# Файл для сохранения ID группы контроля
CONFIG_FILE = 'bot_config.json'

# Настройки прокси (если нужны)
# Формат: "http://user:pass@host:port" или "socks5://user:pass@host:port"
# Можно установить здесь, в конфиге или через переменную окружения TELEGRAM_PROXY
PROXY_URL = None  # Например: "http://proxy.example.com:8080" или "socks5://127.0.0.1:1080"


# Функция для загрузки конфигурации
def load_config():
    global CONTROL_GROUP_ID, PROXY_URL
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, 'r', encoding='utf-8') as f:
                config = json.load(f)
                CONTROL_GROUP_ID = config.get('control_group_id')
                if CONTROL_GROUP_ID:
                    logger.info(f"Loaded CONTROL_GROUP_ID from config: {CONTROL_GROUP_ID}")
                # Загружаем прокси из конфига, если есть
                proxy_from_config = config.get('proxy_url')
                if proxy_from_config:
                    PROXY_URL = proxy_from_config
                    logger.info(f"Loaded PROXY_URL from config")
        except Exception as e:
            logger.error(f"Error loading config: {e}")
    
    # Проверяем переменную окружения для прокси (приоритет выше)
    proxy_from_env = os.getenv('TELEGRAM_PROXY')
    if proxy_from_env:
        PROXY_URL = proxy_from_env
        logger.info(f"Using PROXY_URL from environment variable")


# Функция для сохранения конфигурации
def save_config():
    try:
        config = {
            'control_group_id': CONTROL_GROUP_ID,
            'proxy_url': PROXY_URL if PROXY_URL else None
        }
        with open(CONFIG_FILE, 'w', encoding='utf-8') as f:
            json.dump(config, f, ensure_ascii=False, indent=2)
        logger.info(f"Saved config: CONTROL_GROUP_ID={CONTROL_GROUP_ID}, PROXY_URL={'set' if PROXY_URL else 'not set'}")
    except Exception as e:
        logger.error(f"Error saving config: {e}")


# Загружаем конфигурацию при запуске (включая прокси)
load_config()

# Выводим информацию о загруженном прокси
if PROXY_URL:
    logger.info(f"PROXY_URL загружен: {PROXY_URL}")
else:
    logger.warning("PROXY_URL не установлен!")

# Инициализация бота и диспетчера
# Если прокси указан, используем его
if PROXY_URL:
    try:
        from aiohttp import ClientSession, TCPConnector
        
        if PROXY_URL.startswith('socks5://') or PROXY_URL.startswith('socks4://'):
            # Для SOCKS прокси
            try:
                from aiohttp_socks import ProxyConnector
                connector = ProxyConnector.from_url(PROXY_URL)
                session = ClientSession(connector=connector)
                bot = Bot(token=API_TOKEN, session=session)
            except ImportError:
                logger.warning("aiohttp-socks не установлен. Установите: pip install aiohttp-socks")
                bot = Bot(token=API_TOKEN)
        else:
            # Для HTTP прокси используем параметр proxy в Bot
            # В aiogram 3.x можно передать proxy напрямую
            try:
                # Пробуем передать proxy как параметр (если поддерживается)
                bot = Bot(token=API_TOKEN, proxy=PROXY_URL)
            except TypeError:
                # Если не поддерживается, используем кастомную сессию
                class ProxyClientSession(ClientSession):
                    def __init__(self, *args, **kwargs):
                        self._proxy_url = PROXY_URL
                        super().__init__(*args, **kwargs)
                    
                    async def _request(self, method, url, **kwargs):
                        if 'proxy' not in kwargs and self._proxy_url:
                            kwargs['proxy'] = self._proxy_url
                        return await super()._request(method, url, **kwargs)
                
                session = ProxyClientSession()
                bot = Bot(token=API_TOKEN, session=session)
        
        proxy_display = PROXY_URL.split('@')[-1] if '@' in PROXY_URL else PROXY_URL
        logger.info(f"Используется прокси: {proxy_display}")
    except Exception as e:
        logger.error(f"Ошибка при настройке прокси: {e}. Используется прямое подключение.")
        bot = Bot(token=API_TOKEN)
else:
    bot = Bot(token=API_TOKEN)

dp = Dispatcher()

# Простое хранилище данных в памяти (для aiogram 3.x)
user_data_storage = {}


# Инициализация базы данных
def init_db():
    conn = sqlite3.connect('anon_bot.db')
    cursor = conn.cursor()

    # Таблица пользователей
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS users (
        user_id INTEGER PRIMARY KEY,
        username TEXT,
        first_name TEXT,
        registration_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    ''')

    # Таблица ссылок пользователей
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS user_links (
        user_id INTEGER,
        link_code TEXT PRIMARY KEY,
        is_active BOOLEAN DEFAULT 1,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (user_id) REFERENCES users (user_id)
    )
    ''')

    # Таблица сообщений
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS messages (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        sender_id TEXT,
        receiver_id INTEGER,
        message_type TEXT,
        content TEXT,
        media_file_id TEXT,
        sent_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        is_read BOOLEAN DEFAULT 0,
        FOREIGN KEY (receiver_id) REFERENCES users (user_id)
    )
    ''')

    conn.commit()
    conn.close()


# Генерация уникального кода для ссылки
def generate_link_code(length=10):
    alphabet = string.ascii_lowercase + string.digits
    return ''.join(secrets.choice(alphabet) for _ in range(length))


# Получение или создание пользователя
def get_or_create_user(user_id, username=None, first_name=None):
    conn = sqlite3.connect('anon_bot.db')
    cursor = conn.cursor()

    cursor.execute('SELECT user_id FROM users WHERE user_id = ?', (user_id,))
    user = cursor.fetchone()

    if not user:
        cursor.execute(
            'INSERT INTO users (user_id, username, first_name) VALUES (?, ?, ?)',
            (user_id, username, first_name)
        )
        conn.commit()

    conn.close()
    return True


# Получение или создание ссылки пользователя
def get_user_link(user_id):
    conn = sqlite3.connect('anon_bot.db')
    cursor = conn.cursor()

    cursor.execute('''
        SELECT link_code FROM user_links 
        WHERE user_id = ? AND is_active = 1 
        ORDER BY created_at DESC LIMIT 1
    ''', (user_id,))

    result = cursor.fetchone()

    if result:
        link_code = result[0]
    else:
        # Создаем новую ссылку
        link_code = generate_link_code()
        cursor.execute(
            'INSERT INTO user_links (user_id, link_code) VALUES (?, ?)',
            (user_id, link_code)
        )
        conn.commit()

    conn.close()
    return link_code


# Получение пользователя по коду ссылки
def get_user_by_link(link_code):
    conn = sqlite3.connect('anon_bot.db')
    cursor = conn.cursor()

    cursor.execute('''
        SELECT u.user_id, u.username, u.first_name 
        FROM user_links ul
        JOIN users u ON ul.user_id = u.user_id
        WHERE ul.link_code = ? AND ul.is_active = 1
    ''', (link_code,))

    result = cursor.fetchone()
    conn.close()

    if result:
        return {
            'user_id': result[0],
            'username': result[1],
            'first_name': result[2]
        }
    return None


# Сохранение сообщения
def save_message(sender_id, receiver_id, message_type, content, media_file_id=None):
    conn = sqlite3.connect('anon_bot.db')
    cursor = conn.cursor()

    cursor.execute('''
        INSERT INTO messages (sender_id, receiver_id, message_type, content, media_file_id)
        VALUES (?, ?, ?, ?, ?)
    ''', (sender_id, receiver_id, message_type, content, media_file_id))

    conn.commit()
    message_id = cursor.lastrowid
    conn.close()

    return message_id


# Команда /start
@dp.message(Command("start"))
async def cmd_start(message: Message, command: CommandObject = None):
    user_id = message.from_user.id
    username = message.from_user.username
    first_name = message.from_user.first_name

    # Регистрируем пользователя
    get_or_create_user(user_id, username, first_name)

    if command and command.args:
        # Пользователь перешел по ссылке
        link_code = command.args
        receiver = get_user_by_link(link_code)

        if receiver:
            # Сохраняем идентификатор отправителя в состоянии
            user_data_storage[message.chat.id] = {'receiving_for': receiver['user_id']}

            welcome_text = (
                "🚀 Здесь можно отправить анонимное сообщение человеку, который опубликовал эту ссылку\n\n\n"
                "🖊 Напишите сюда всё, что хотите ему передать, и через несколько секунд он получит ваше сообщение, но не будет знать от кого\n\n"
                "Отправить можно фото, видео, 💬 текст, 🔊 голосовые, 📷 видеосообщения (кружки), а также ✨ стикеры"
            )

            # Создаем клавиатуру с кнопкой "Отменить"
            cancel_keyboard = InlineKeyboardBuilder()
            cancel_keyboard.row(InlineKeyboardButton(
                text="❌ Отменить",
                callback_data="cancel_message"
            ))

            await message.answer(
                welcome_text,
                reply_markup=cancel_keyboard.as_markup()
            )
        else:
            await message.answer("❌ Ссылка недействительна или была отключена владельцем.")
    else:
        # Пользователь хочет получить свою ссылку
        link_code = get_user_link(user_id)
        bot_username = (await bot.get_me()).username
        personal_link = f"https://t.me/{bot_username}?start={link_code}"

        # Создаем клавиатуру с кнопками
        keyboard = InlineKeyboardBuilder()
        keyboard.row(InlineKeyboardButton(
            text="📋 Скопировать ссылку",
            callback_data="copy_link"
        ))
        keyboard.row(InlineKeyboardButton(
            text="📊 Статистика",
            callback_data="stats"
        ))
        keyboard.row(InlineKeyboardButton(
            text="⚙️ Настройки",
            callback_data="settings"
        ))

        welcome_text = (
            f"👋 Привет, {first_name}!\n\n"
            "Начните получать анонимные вопросы прямо сейчас!\n\n"
            f"👉 {personal_link}\n\n"
            "Разместите эту ссылку ☝️ в описании своего профиля Telegram, "
            "TikTok, Instagram (stories), чтобы вам могли написать 💬\n\n"
            "Вы также можете:\n"
            "• Поделиться ссылкой с друзьями\n"
            "• Отслеживать статистику сообщений\n"
            "• Управлять настройками приватности"
        )

        await message.answer(
            welcome_text,
            reply_markup=keyboard.as_markup(),
            link_preview_options=LinkPreviewOptions(is_disabled=False)
        )

        # Сохраняем ссылку в состоянии для копирования
        if message.chat.id not in user_data_storage:
            user_data_storage[message.chat.id] = {}
        user_data_storage[message.chat.id]['personal_link'] = personal_link


# Обработка кнопки "Скопировать ссылку"
from aiogram.filters import Filter


class CallbackDataFilter(Filter):
    def __init__(self, data):
        self.data = data

    async def __call__(self, callback_query: CallbackQuery) -> bool:
        return callback_query.data == self.data


@dp.callback_query(CallbackDataFilter("copy_link"))
async def copy_link(callback: CallbackQuery):
    data = user_data_storage.get(callback.message.chat.id, {})
    personal_link = data.get('personal_link', '')

    if personal_link:
        # Отправляем ссылку отдельным сообщением для лучшего отображения превью
        await callback.message.answer(
            f"📋 Ваша ссылка:\n\n{personal_link}",
            link_preview_options=LinkPreviewOptions(is_disabled=False)
        )
        await callback.answer("Ссылка отправлена в чат", show_alert=False)
    else:
        await callback.answer("Ошибка: ссылка не найдена", show_alert=True)


# Обработка кнопки "Статистика"
@dp.callback_query(CallbackDataFilter("stats"))
async def show_stats(callback: CallbackQuery):
    user_id = callback.from_user.id
    conn = sqlite3.connect('anon_bot.db')
    cursor = conn.cursor()

    # Получаем статистику
    cursor.execute('''
        SELECT 
            COUNT(*) as total_messages,
            SUM(CASE WHEN is_read = 1 THEN 1 ELSE 0 END) as read_messages
        FROM messages 
        WHERE receiver_id = ?
    ''', (user_id,))

    stats = cursor.fetchone()
    conn.close()

    if stats and stats[0]:
        total, read = stats
        stats_text = (
            f"📊 Ваша статистика:\n\n"
            f"• Всего сообщений: {total}\n"
            f"• Прочитано: {read}\n"
            f"• Не прочитано: {total - read}"
        )
    else:
        stats_text = "📊 У вас пока нет полученных сообщений."

    keyboard = InlineKeyboardBuilder()
    keyboard.row(InlineKeyboardButton(
        text="🔙 Назад",
        callback_data="back_to_main"
    ))

    await callback.message.edit_text(
        stats_text,
        reply_markup=keyboard.as_markup()
    )
    await callback.answer()


# Обработка кнопки "Настройки"
@dp.callback_query(CallbackDataFilter("settings"))
async def show_settings(callback: CallbackQuery):
    user_id = callback.from_user.id

    # Проверяем активна ли ссылка
    conn = sqlite3.connect('anon_bot.db')
    cursor = conn.cursor()
    cursor.execute('SELECT is_active FROM user_links WHERE user_id = ? ORDER BY created_at DESC LIMIT 1', (user_id,))
    result = cursor.fetchone()
    is_active = result[0] if result else 1
    conn.close()

    status_text = "🟢 Активна" if is_active else "🔴 Неактивна"

    settings_text = (
        f"⚙️ Настройки\n\n"
        f"Статус ссылки: {status_text}\n\n"
        "Вы можете:\n"
        "• Включить/выключить прием сообщений\n"
        "• Сгенерировать новую ссылку"
    )

    keyboard = InlineKeyboardBuilder()
    keyboard.row(
        InlineKeyboardButton(
            text="🔄 Новая ссылка",
            callback_data="new_link"
        ),
        InlineKeyboardButton(
            text="🔴 Выключить" if is_active else "🟢 Включить",
            callback_data="toggle_link"
        )
    )
    keyboard.row(InlineKeyboardButton(
        text="🔙 Назад",
        callback_data="back_to_main"
    ))

    await callback.message.edit_text(
        settings_text,
        reply_markup=keyboard.as_markup()
    )
    await callback.answer()


# Включение/выключение ссылки
@dp.callback_query(CallbackDataFilter("toggle_link"))
async def toggle_link(callback: CallbackQuery):
    user_id = callback.from_user.id

    conn = sqlite3.connect('anon_bot.db')
    cursor = conn.cursor()

    # Получаем текущий статус
    cursor.execute('SELECT is_active FROM user_links WHERE user_id = ? ORDER BY created_at DESC LIMIT 1', (user_id,))
    result = cursor.fetchone()

    if result:
        new_status = 0 if result[0] else 1

        # Обновляем статус
        cursor.execute(
            'UPDATE user_links SET is_active = ? WHERE user_id = ?',
            (new_status, user_id)
        )
        conn.commit()

        status_text = "🟢 включена" if new_status else "🔴 выключена"
        await callback.answer(f"Ссылка {status_text}")

        # Возвращаемся к настройкам
        await show_settings(callback)

    conn.close()


# Генерация новой ссылки
@dp.callback_query(CallbackDataFilter("new_link"))
async def new_link(callback: CallbackQuery):
    user_id = callback.from_user.id

    # Деактивируем старые ссылки
    conn = sqlite3.connect('anon_bot.db')
    cursor = conn.cursor()
    cursor.execute(
        'UPDATE user_links SET is_active = 0 WHERE user_id = ?',
        (user_id,)
    )

    # Создаем новую ссылку
    link_code = generate_link_code()
    cursor.execute(
        'INSERT INTO user_links (user_id, link_code) VALUES (?, ?)',
        (user_id, link_code)
    )
    conn.commit()
    conn.close()

    bot_username = (await bot.get_me()).username
    personal_link = f"https://t.me/{bot_username}?start={link_code}"

    # Сохраняем новую ссылку
    if callback.message.chat.id not in user_data_storage:
        user_data_storage[callback.message.chat.id] = {}
    user_data_storage[callback.message.chat.id]['personal_link'] = personal_link

    await callback.answer(f"✅ Новая ссылка создана!")
    await show_settings(callback)


# Возврат к главному меню
@dp.callback_query(CallbackDataFilter("back_to_main"))
async def back_to_main(callback: CallbackQuery):
    user_id = callback.from_user.id
    username = callback.from_user.username
    first_name = callback.from_user.first_name

    link_code = get_user_link(user_id)
    bot_username = (await bot.get_me()).username
    personal_link = f"https://t.me/{bot_username}?start={link_code}"

    keyboard = InlineKeyboardBuilder()
    keyboard.row(InlineKeyboardButton(
        text="📋 Скопировать ссылку",
        callback_data="copy_link"
    ))
    keyboard.row(InlineKeyboardButton(
        text="📊 Статистика",
        callback_data="stats"
    ))
    keyboard.row(InlineKeyboardButton(
        text="⚙️ Настройки",
        callback_data="settings"
    ))

    welcome_text = (
        f"👋 Привет, {first_name}!\n\n"
        "Начните получать анонимные вопросы прямо сейчас!\n\n"
        f"👉 {personal_link}\n\n"
        "Разместите эту ссылку ☝️ в описании своего профиля Telegram, "
        "TikTok, Instagram (stories), чтобы вам могли написать 💬\n\n"
        "Вы также можете:\n"
        "• Поделиться ссылкой с друзьями\n"
        "• Отслеживать статистику сообщений\n"
        "• Управлять настройками приватности"
    )

    await callback.message.edit_text(
        welcome_text,
        reply_markup=keyboard.as_markup(),
        link_preview_options=LinkPreviewOptions(is_disabled=False)
    )

    # Сохраняем ссылку
    if callback.message.chat.id not in user_data_storage:
        user_data_storage[callback.message.chat.id] = {}
    user_data_storage[callback.message.chat.id]['personal_link'] = personal_link

    await callback.answer()


# Обработка кнопки "Отменить"
@dp.callback_query(CallbackDataFilter("cancel_message"))
async def cancel_message(callback: CallbackQuery):
    try:
        # Очищаем состояние отправки сообщения
        if callback.message.chat.id in user_data_storage:
            user_data_storage[callback.message.chat.id].pop('receiving_for', None)
            user_data_storage[callback.message.chat.id].pop('replying_to', None)

        await callback.message.edit_text(
            "❌ Отправка сообщения отменена.\n\n"
            "Вы можете начать заново, перейдя по ссылке."
        )
        await callback.answer("Отправка отменена")
    except Exception as e:
        logger.error(f"Error in cancel_message: {e}")
        await callback.answer("❌ Ошибка. Попробуйте снова.", show_alert=True)


# Обработка кнопки "Ответить этому сообщению"
@dp.callback_query(lambda c: c.data and c.data.startswith("reply_to_"))
async def reply_to_message(callback: CallbackQuery):
    try:
        # Извлекаем message_id и sender_id из callback_data
        parts = callback.data.split("_")
        message_id = int(parts[2])
        sender_id = int(parts[3])

        # Сохраняем информацию о том, что пользователь хочет ответить
        if callback.message.chat.id not in user_data_storage:
            user_data_storage[callback.message.chat.id] = {}
        user_data_storage[callback.message.chat.id]['receiving_for'] = sender_id
        user_data_storage[callback.message.chat.id]['replying_to'] = message_id

        # Получаем текст оригинального сообщения для контекста
        conn = sqlite3.connect('anon_bot.db')
        cursor = conn.cursor()
        cursor.execute('SELECT content FROM messages WHERE id = ?', (message_id,))
        original_message = cursor.fetchone()
        conn.close()

        original_text = original_message[0] if original_message else "сообщение"

        await callback.message.edit_text(
            f"💬 Вы отвечаете на сообщение:\n\n"
            f"<i>\"{original_text}\"</i>\n\n"
            f"Напишите ваш ответ ниже:",
            parse_mode="HTML"
        )
        await callback.answer("Готово! Напишите ваш ответ.")
    except Exception as e:
        logger.error(f"Error in reply_to_message: {e}")
        await callback.answer("❌ Ошибка. Попробуйте снова.", show_alert=True)


# Обработка кнопки "Написать ещё!"
@dp.callback_query(lambda c: c.data and c.data.startswith("write_more_"))
async def write_more(callback: CallbackQuery):
    try:
        # Извлекаем receiver_id из callback_data
        receiver_id = int(callback.data.split("_")[-1])

        # Сохраняем идентификатор получателя в состоянии
        if callback.message.chat.id not in user_data_storage:
            user_data_storage[callback.message.chat.id] = {}
        user_data_storage[callback.message.chat.id]['receiving_for'] = receiver_id

        # Получаем информацию о получателе
        conn = sqlite3.connect('anon_bot.db')
        cursor = conn.cursor()
        cursor.execute('SELECT first_name FROM users WHERE user_id = ?', (receiver_id,))
        receiver_info = cursor.fetchone()
        conn.close()

        receiver_name = receiver_info[0] if receiver_info and receiver_info[0] else "пользователю"

        await callback.message.edit_text(
            f"✏️ Вы можете написать ещё одно сообщение {receiver_name}.\n\n"
            "Просто отправьте текст сообщения ниже:"
        )
        await callback.answer("Готово! Отправьте ваше сообщение.")
    except Exception as e:
        logger.error(f"Error in write_more: {e}")
        await callback.answer("❌ Ошибка. Попробуйте снова.", show_alert=True)


# Обработка кнопки "Удалить сообщение!"
@dp.callback_query(lambda c: c.data and c.data.startswith("delete_message_"))
async def delete_message(callback: CallbackQuery):
    try:
        # Извлекаем message_id и receiver_id из callback_data
        parts = callback.data.split("_")
        message_id = int(parts[2])
        receiver_id = int(parts[3])

        # Получаем информацию о сообщении из базы данных
        conn = sqlite3.connect('anon_bot.db')
        cursor = conn.cursor()
        cursor.execute(
            'SELECT media_file_id FROM messages WHERE id = ?',
            (message_id,)
        )
        message_info = cursor.fetchone()
        conn.close()

        if not message_info:
            await callback.answer("❌ Сообщение не найдено.", show_alert=True)
            return

        sent_message_id = message_info[0]
        deleted = False

        # Пытаемся удалить сообщение у получателя
        if sent_message_id:
            try:
                await bot.delete_message(
                    chat_id=receiver_id,
                    message_id=int(sent_message_id)
                )
                deleted = True
            except Exception as e:
                logger.error(f"Error deleting message: {e}")
                # Сообщение может быть уже удалено или прошло более 48 часов

        if deleted:
            await callback.message.edit_text(
                "✅ Сообщение успешно удалено у получателя!"
            )
            await callback.answer("Сообщение удалено")
        else:
            await callback.message.edit_text(
                "⚠️ Не удалось удалить сообщение.\n\n"
                "Возможные причины:\n"
                "• Сообщение было отправлено более 48 часов назад\n"
                "• Сообщение уже было удалено\n"
                "• Получатель удалил бота\n\n"
                "Вы можете попросить получателя удалить сообщение вручную."
            )
            await callback.answer("Не удалось удалить сообщение", show_alert=True)

    except Exception as e:
        logger.error(f"Error in delete_message: {e}")
        await callback.answer("❌ Ошибка при удалении сообщения.", show_alert=True)


# Обработка текстовых сообщений (анонимные)
@dp.message()
async def handle_text_message(message: Message):
    user_id = message.from_user.id

    # Проверяем, находится ли пользователь в режиме отправки анонимного сообщения или ответа
    data = user_data_storage.get(message.chat.id, {})
    receiver_id = data.get('receiving_for')
    replying_to = data.get('replying_to')

    if receiver_id and message.text:
        # Это анонимное сообщение или ответ
        # Сохраняем сообщение
        message_id = save_message(
            sender_id=f"anon_{user_id}",
            receiver_id=receiver_id,
            message_type="text",
            content=message.text
        )

        # Если это ответ на сообщение, получаем информацию об оригинальном сообщении
        original_message_text = ""
        if replying_to:
            conn = sqlite3.connect('anon_bot.db')
            cursor = conn.cursor()
            cursor.execute('SELECT content FROM messages WHERE id = ?', (replying_to,))
            original_msg = cursor.fetchone()
            conn.close()
            if original_msg:
                original_message_text = original_msg[0]

        # Получаем информацию об отправителе для лога
        sender_username = message.from_user.username
        sender_username_display = f"@{sender_username}" if sender_username else "❌ Нет username"
        sender_first_name = message.from_user.first_name or "Не указано"
        sender_last_name = message.from_user.last_name or ""
        sender_full_name = f"{sender_first_name} {sender_last_name}".strip()

        # Получаем информацию о получателе
        conn = sqlite3.connect('anon_bot.db')
        cursor = conn.cursor()
        cursor.execute('SELECT username, first_name FROM users WHERE user_id = ?', (receiver_id,))
        receiver_info = cursor.fetchone()
        conn.close()

        receiver_username = receiver_info[0] if receiver_info and receiver_info[0] else None
        receiver_username_display = f"@{receiver_username}" if receiver_username else "❌ Нет username"
        receiver_name = receiver_info[1] if receiver_info and receiver_info[1] else "Не указано"

        # Отправляем сообщение получателю или ответ отправителю
        message_sent = False
        sent_message_to_receiver = None
        try:
            if replying_to:
                # Это ответ на сообщение - отправляем отправителю оригинального сообщения
                # receiver_id здесь - это ID отправителя оригинального сообщения
                reply_text = (
                    f"💬 Тебе ответили на твоё сообщение:\n\n"
                    f"<i>\"{original_message_text}\"</i>\n\n"
                    f"📩 Ответ:\n{message.text}"
                )

                sent_message_to_receiver = await bot.send_message(
                    receiver_id,
                    reply_text,
                    parse_mode="HTML"
                )
            else:
                # Это новое анонимное сообщение
                # Формируем сообщение в новом формате с цитатой
                message_text = (
                    f"🩷 У тебя новое сообщение!\n\n"
                    f"<blockquote>{message.text}</blockquote>\n\n"
                    f"↩️ Свайпни для ответа"
                )

                # Создаем клавиатуру с кнопкой "Ответить"
                reply_keyboard = InlineKeyboardBuilder()
                reply_keyboard.row(InlineKeyboardButton(
                    text="💬 Ответить этому сообщению",
                    callback_data=f"reply_to_{message_id}_{user_id}"
                ))

                sent_message_to_receiver = await bot.send_message(
                    receiver_id,
                    message_text,
                    reply_markup=reply_keyboard.as_markup(),
                    parse_mode="HTML"
                )

            # Сохраняем ID сообщения, отправленного получателю, в базе данных
            if sent_message_to_receiver:
                conn = sqlite3.connect('anon_bot.db')
                cursor = conn.cursor()
                cursor.execute(
                    'UPDATE messages SET media_file_id = ? WHERE id = ?',
                    (str(sent_message_to_receiver.message_id), message_id)
                )
                conn.commit()
                conn.close()

            # Создаем клавиатуру с кнопками (только для новых сообщений, не для ответов)
            if not replying_to:
                keyboard = InlineKeyboardBuilder()
                keyboard.row(InlineKeyboardButton(
                    text="✏️ Написать ещё!",
                    callback_data=f"write_more_{receiver_id}"
                ))
                keyboard.row(InlineKeyboardButton(
                    text="🗑️ Удалить сообщение!",
                    callback_data=f"delete_message_{message_id}_{receiver_id}"
                ))

                # Сохраняем информацию о сообщении
                if message.chat.id not in user_data_storage:
                    user_data_storage[message.chat.id] = {}
                user_data_storage[message.chat.id]['last_message_id'] = message_id
                user_data_storage[message.chat.id]['last_receiver_id'] = receiver_id

                await message.answer(
                    "✅ Сообщение отправлено, ожидайте ответ!",
                    reply_markup=keyboard.as_markup()
                )
            else:
                # Это ответ - показываем другое сообщение
                await message.answer("✅ Ваш ответ отправлен!")
                # Очищаем состояние ответа
                if message.chat.id in user_data_storage:
                    user_data_storage[message.chat.id].pop('replying_to', None)

            message_sent = True
        except Exception as e:
            logger.error(f"Error sending message: {e}")
            await message.answer("❌ Не удалось отправить сообщение. Возможно, пользователь заблокировал бота.")

        # Отправляем лог в группу контроля (всегда, независимо от успеха отправки получателю)
        if CONTROL_GROUP_ID:
            try:
                # Формируем сообщение для группы контроля
                status_emoji = "✅" if message_sent else "❌"
                log_message = (
                    f"🔍 <b>ЛОГ АНОНИМНОГО СООБЩЕНИЯ</b>\n\n"
                    f"📝 ID сообщения: <code>#{message_id}</code>\n"
                    f"⏰ Время: <code>{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</code>\n"
                    f"📊 Статус: {status_emoji} <b>{'Отправлено' if message_sent else 'Ошибка отправки'}</b>\n\n"
                    f"👤 <b>ОТПРАВИТЕЛЬ:</b>\n"
                    f"   • ID: <code>{user_id}</code>\n"
                    f"   • Username: {sender_username_display}\n"
                    f"   • Имя: <b>{sender_full_name}</b>\n"
                    f"   • Профиль: <a href='tg://user?id={user_id}'>Открыть</a>\n\n"
                    f"📨 <b>ПОЛУЧАТЕЛЬ:</b>\n"
                    f"   • ID: <code>{receiver_id}</code>\n"
                    f"   • Username: {receiver_username_display}\n"
                    f"   • Имя: <b>{receiver_name}</b>\n"
                    f"   • Профиль: <a href='tg://user?id={receiver_id}'>Открыть</a>\n\n"
                    f"💬 <b>ТЕКСТ СООБЩЕНИЯ:</b>\n"
                    f"<code>{message.text}</code>"
                )

                await bot.send_message(
                    CONTROL_GROUP_ID,
                    log_message,
                    parse_mode="HTML"
                )
                logger.info(f"Log sent to control group {CONTROL_GROUP_ID}")
            except Exception as e:
                logger.error(f"Error sending log to control group {CONTROL_GROUP_ID}: {e}")
                logger.error(f"Exception details: {type(e).__name__}: {str(e)}")
        else:
            logger.warning("CONTROL_GROUP_ID is not set, log not sent")

        # Логирование в консоль
        status_text = "✅ Отправлено" if message_sent else "❌ Ошибка отправки"
        message_type_text = "Ответ на сообщение" if replying_to else "Новое сообщение"

        console_log = (
            f"\n{'=' * 60}\n"
            f"🔍 ЛОГ АНОНИМНОГО СООБЩЕНИЯ\n"
            f"{'=' * 60}\n"
            f"📝 ID сообщения: #{message_id}\n"
            f"⏰ Время: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n"
            f"📊 Статус: {status_text}\n"
            f"📋 Тип: {message_type_text}\n\n"
            f"👤 ОТПРАВИТЕЛЬ:\n"
            f"   • ID: {user_id}\n"
            f"   • Username: {sender_username_display}\n"
            f"   • Имя: {sender_full_name}\n\n"
            f"📨 ПОЛУЧАТЕЛЬ:\n"
            f"   • ID: {receiver_id}\n"
            f"   • Username: {receiver_username_display}\n"
            f"   • Имя: {receiver_name}\n\n"
            f"💬 ТЕКСТ СООБЩЕНИЯ:\n"
            f"{message.text}\n"
            f"{'=' * 60}\n"
        )

        print(console_log)
        logger.info(
            f"Message #{message_id} from {sender_full_name} ({sender_username_display}) to {receiver_name} ({receiver_username_display}): {message.text[:50]}...")


# Команда /help
@dp.message(Command("help"))
async def cmd_help(message: Message):
    help_text = (
        "🤖 Помощь по использованию бота:\n\n"
        "Для получения ссылки:\n"
        "• Нажмите /start - получите свою уникальную ссылку\n\n"
        "Для отправки анонимного сообщения:\n"
        "• Перейдите по чужой ссылке\n"
        "• Отправьте текст\n\n"
        "Другие команды:\n"
        "• /stats - показать статистику сообщений\n"
        "• /stop - временно отключить прием сообщений\n"
        "• /newlink - сгенерировать новую ссылку\n\n"
        "Бот поддерживает отправку текстовых сообщений."
    )

    await message.answer(help_text)


# Команда /stats
@dp.message(Command("stats"))
async def cmd_stats(message: Message):
    user_id = message.from_user.id
    conn = sqlite3.connect('anon_bot.db')
    cursor = conn.cursor()

    cursor.execute('''
        SELECT 
            COUNT(*) as total_messages,
            SUM(CASE WHEN is_read = 1 THEN 1 ELSE 0 END) as read_messages
        FROM messages 
        WHERE receiver_id = ?
    ''', (user_id,))

    stats = cursor.fetchone()
    conn.close()

    if stats and stats[0]:
        total, read = stats
        stats_text = (
            f"📊 Ваша статистика:\n\n"
            f"• Всего сообщений: {total}\n"
            f"• Прочитано: {read}\n"
            f"• Не прочитано: {total - read}"
        )
    else:
        stats_text = "📊 У вас пока нет полученных сообщений."

    await message.answer(stats_text)


# Команда /stop
@dp.message(Command("stop"))
async def cmd_stop(message: Message):
    user_id = message.from_user.id

    conn = sqlite3.connect('anon_bot.db')
    cursor = conn.cursor()
    cursor.execute(
        'UPDATE user_links SET is_active = 0 WHERE user_id = ?',
        (user_id,)
    )
    conn.commit()
    conn.close()

    await message.answer(
        "🔴 Прием анонимных сообщений временно отключен.\n"
        "Чтобы включить снова, используйте /start или кнопку в меню."
    )


# Команда /setgroup - автоматическая установка ID группы (если команда отправлена из группы)
@dp.message(Command("setgroup"))
async def cmd_setgroup(message: Message):
    global CONTROL_GROUP_ID

    # Проверяем, что команда отправлена из группы
    if message.chat.type not in ['group', 'supergroup']:
        await message.answer(
            "❌ Эта команда работает только в группах!\n\n"
            "Отправьте команду /setgroup прямо в группе, где хотите получать логи."
        )
        return

    try:
        group_id = message.chat.id
        CONTROL_GROUP_ID = group_id
        save_config()  # Сохраняем в файл

        # Пробуем отправить проверочное сообщение
        try:
            await bot.send_message(
                CONTROL_GROUP_ID,
                "✅ Бот успешно подключен к группе контроля!\n"
                "Теперь все анонимные сообщения будут логироваться сюда."
            )
            await message.answer(
                f"✅ ID группы автоматически установлен!\n"
                f"• ID: <code>{CONTROL_GROUP_ID}</code>\n"
                f"• Название: {message.chat.title}\n\n"
                f"Проверочное сообщение отправлено в группу.\n"
                f"Логирование активно!",
                parse_mode="HTML"
            )
        except Exception as e:
            await message.answer(
                f"⚠️ ID группы установлен: <code>{CONTROL_GROUP_ID}</code>\n"
                f"Но не удалось отправить проверочное сообщение.\n"
                f"Убедитесь, что бот имеет права на отправку сообщений.\n\n"
                f"Ошибка: {str(e)}\n\n"
                f"ID сохранен, логирование будет работать.",
                parse_mode="HTML"
            )
            logger.error(f"Error sending test message to control group: {e}")
    except Exception as e:
        await message.answer(f"❌ Ошибка при установке ID группы: {str(e)}")
        logger.error(f"Error setting group ID: {e}")


# Команда /getcontrolgroup - проверка текущего ID группы контроля
@dp.message(Command("getcontrolgroup"))
async def cmd_getcontrolgroup(message: Message):
    if CONTROL_GROUP_ID:
        try:
            # Пробуем получить информацию о группе
            chat = await bot.get_chat(CONTROL_GROUP_ID)
            await message.answer(
                f"✅ ID группы контроля установлен:\n"
                f"• ID: <code>{CONTROL_GROUP_ID}</code>\n"
                f"• Название: {chat.title if hasattr(chat, 'title') else 'Неизвестно'}\n\n"
                f"Логирование активно.",
                parse_mode="HTML"
            )
        except Exception as e:
            await message.answer(
                f"⚠️ ID группы установлен: <code>{CONTROL_GROUP_ID}</code>\n"
                f"Но не удалось получить информацию о группе.\n"
                f"Ошибка: {str(e)}",
                parse_mode="HTML"
            )
    else:
        await message.answer(
            "❌ ID группы контроля не установлен.\n\n"
            "Способы установки:\n"
            "1. Отправьте /setgroup в группе (автоматически)\n"
            "2. Используйте /setcontrolgroup <ID_группы> (вручную)\n\n"
            "Чтобы получить ID группы:\n"
            "• Добавьте @userinfobot в группу\n"
            "• Или используйте @RawDataBot\n"
            "• Или отправьте /setgroup прямо в группе"
        )


# Команда /setcontrolgroup - установка ID группы для контроля (только для администраторов)
@dp.message(Command("setcontrolgroup"))
async def cmd_setcontrolgroup(message: Message, command: CommandObject = None):
    global CONTROL_GROUP_ID

    # Проверяем, что команда вызвана с аргументом
    if not command or not command.args:
        await message.answer(
            "❌ Использование: /setcontrolgroup <ID_группы>\n\n"
            "<b>Способы получения ID группы:</b>\n\n"
            "1. <b>Автоматически:</b> Отправьте /setgroup прямо в группе\n\n"
            "2. <b>Через ботов:</b>\n"
            "   • Добавьте @userinfobot в группу\n"
            "   • Или используйте @RawDataBot\n"
            "   • Отправьте любое сообщение - бот покажет ID\n\n"
            "3. <b>Через веб-версию Telegram:</b>\n"
            "   • Откройте группу в web.telegram.org\n"
            "   • ID будет в URL (после /c/)\n\n"
            "<b>Пример:</b> /setcontrolgroup -1001234567890\n\n"
            "<b>Важно:</b> Если бота нельзя добавить в группу:\n"
            "1. Откройте @BotFather\n"
            "2. Выберите вашего бота\n"
            "3. Bot Settings → Group Privacy\n"
            "4. Выберите 'Disable' (отключить приватность)",
            parse_mode="HTML"
        )
        return

    try:
        group_id = int(command.args.strip())
        CONTROL_GROUP_ID = group_id
        save_config()  # Сохраняем в файл

        # Проверяем, что бот может отправлять сообщения в группу
        try:
            await bot.send_message(
                CONTROL_GROUP_ID,
                "✅ Бот успешно подключен к группе контроля!\n"
                "Теперь все анонимные сообщения будут логироваться сюда."
            )
            await message.answer(
                f"✅ ID группы контроля установлен: {CONTROL_GROUP_ID}\n"
                "Проверочное сообщение отправлено в группу.\n"
                "Конфигурация сохранена."
            )
        except Exception as e:
            await message.answer(
                f"⚠️ ID группы установлен, но не удалось отправить проверочное сообщение.\n"
                f"Убедитесь, что бот добавлен в группу и имеет права на отправку сообщений.\n\n"
                f"Ошибка: {str(e)}\n\n"
                f"ID сохранен: {CONTROL_GROUP_ID}"
            )
            logger.error(f"Error sending test message to control group: {e}")
    except ValueError:
        await message.answer("❌ Неверный формат ID группы. ID должен быть числом (например: -1001234567890)")


# Команда /newlink
@dp.message(Command("newlink"))
async def cmd_newlink(message: Message):
    user_id = message.from_user.id

    # Деактивируем старые ссылки
    conn = sqlite3.connect('anon_bot.db')
    cursor = conn.cursor()
    cursor.execute(
        'UPDATE user_links SET is_active = 0 WHERE user_id = ?',
        (user_id,)
    )

    # Создаем новую ссылку
    link_code = generate_link_code()
    cursor.execute(
        'INSERT INTO user_links (user_id, link_code) VALUES (?, ?)',
        (user_id, link_code)
    )
    conn.commit()
    conn.close()

    bot_username = (await bot.get_me()).username
    personal_link = f"https://t.me/{bot_username}?start={link_code}"

    await message.answer(
        f"✅ Новая ссылка создана!\n\n"
        f"{personal_link}\n\n"
        "Разместите ее в своем профиле, чтобы получать сообщения.",
        link_preview_options=LinkPreviewOptions(is_disabled=False)
    )


# Запуск бота
async def main():
    # Инициализируем базу данных
    init_db()

    # Явный вывод для Railway
    import sys
    sys.stdout.flush()
    sys.stderr.flush()
    
    print("=" * 60)
    print("🤖 БОТ ЗАПУСКАЕТСЯ...")
    print("=" * 60)
    print(f"📱 Используйте команду /start в Telegram")
    sys.stdout.flush()
    
    # Пытаемся получить информацию о боте с обработкой ошибок
    try:
        bot_info = await bot.get_me()
        print(f"🔗 Ваш бот: https://t.me/{bot_info.username}")
        print(f"✅ Бот подключен: @{bot_info.username} ({bot_info.first_name})")
    except Exception as e:
        print(f"⚠️ Не удалось подключиться к Telegram API: {e}")
        print("💡 Возможные решения:")
        print("   1. Проверьте интернет-соединение")
        print("   2. Проверьте, не заблокирован ли Telegram на хостинге")
        if not PROXY_URL:
            print("   3. ⚠️ ВАЖНО: Настройте прокси!")
            print("      - Откройте bot_config.json и добавьте:")
            print('        "proxy_url": "http://proxy.example.com:8080"')
            print("      - Или установите переменную: export TELEGRAM_PROXY='...'")
            print("      - См. инструкцию в PROXY_SETUP.md")
        else:
            print(f"   3. Проверьте настройки прокси: {PROXY_URL.split('@')[-1] if '@' in PROXY_URL else PROXY_URL}")
        print("   4. Проверьте правильность токена бота")
        print("\n🔄 Продолжаю запуск... (бот попробует подключиться при первом обновлении)")

    if CONTROL_GROUP_ID:
        print(f"✅ ID группы контроля загружен: {CONTROL_GROUP_ID}")
        print("📋 Логирование анонимных сообщений активно")
    else:
        print("⚠️ ID группы контроля не установлен")
        print("💡 Используйте команду /setcontrolgroup <ID_группы> для установки")
    
    if PROXY_URL:
        proxy_display = PROXY_URL.split('@')[-1] if '@' in PROXY_URL else PROXY_URL
        print(f"🔒 Используется прокси: {proxy_display}")
    else:
        print("🌐 Прокси не настроен (прямое подключение)")

    # Запускаем бота с обработкой ошибок и повторными попытками
    max_retries = 5
    retry_delay = 10  # секунд
    
    for attempt in range(1, max_retries + 1):
        try:
            print(f"\n🔄 Попытка подключения {attempt}/{max_retries}...")
            await dp.start_polling(bot, allowed_updates=["message", "callback_query"])
            break  # Успешное подключение
        except Exception as e:
            error_msg = str(e)
            logger.error(f"Ошибка при запуске бота (попытка {attempt}/{max_retries}): {e}")
            
            if "Cannot connect to host" in error_msg or "Network is unreachable" in error_msg:
                if attempt < max_retries:
                    print(f"⚠️ Не удалось подключиться. Повторная попытка через {retry_delay} секунд...")
                    await asyncio.sleep(retry_delay)
                    continue
                else:
                    print(f"\n❌ Не удалось подключиться после {max_retries} попыток")
                    print("\n💡 Решения:")
                    print("   1. Настройте прокси в bot.py или bot_config.json:")
                    print("      PROXY_URL = 'http://proxy.example.com:8080'")
                    print("   2. Или через переменную окружения:")
                    print("      export TELEGRAM_PROXY='http://proxy.example.com:8080'")
                    print("   3. Проверьте доступность api.telegram.org:")
                    print("      curl -I https://api.telegram.org")
                    print("   4. Обратитесь к администратору хостинга")
                    raise
            else:
                # Другие ошибки - сразу падаем
                print(f"\n❌ Критическая ошибка: {e}")
                raise


if __name__ == "__main__":
    try:
        print("🚀 Запуск бота...")
        import sys
        sys.stdout.flush()
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n⚠️ Бот остановлен пользователем")
    except Exception as e:
        print(f"\n❌ КРИТИЧЕСКАЯ ОШИБКА: {e}")
        import traceback
        traceback.print_exc()
        import sys
        sys.exit(1)

