# Руководство по установке бота на хостинге

## Рекомендуемые бесплатные хостинги (без блокировки Telegram)

### 1. Railway.app (РЕКОМЕНДУЕТСЯ) ⭐
- ✅ Бесплатный план: $5 кредитов в месяц
- ✅ Не блокирует Telegram
- ✅ Автоматический деплой из GitHub
- ✅ Простая настройка

### 2. Render.com
- ✅ Бесплатный план доступен
- ✅ Не блокирует Telegram
- ✅ Автоматический деплой
- ⚠️ Может "засыпать" на бесплатном плане

### 3. PythonAnywhere
- ✅ Бесплатный план
- ✅ Простой интерфейс
- ⚠️ Может блокировать некоторые сайты

---

## Установка на Railway.app (РЕКОМЕНДУЕТСЯ)

### Шаг 1: Регистрация
1. Зайдите на https://railway.app
2. Зарегистрируйтесь через GitHub
3. Подтвердите email

### Шаг 2: Создание проекта
1. Нажмите "New Project"
2. Выберите "Deploy from GitHub repo"
3. Подключите ваш GitHub репозиторий
   - Если репозитория нет, создайте его на GitHub
   - Загрузите файлы бота в репозиторий

### Шаг 3: Настройка переменных окружения
1. В проекте Railway нажмите на ваш сервис
2. Перейдите в "Variables"
3. Добавьте переменную:
   - Key: `BOT_TOKEN`
   - Value: `8434619215:AAEQG1MdCKv2ttDZNWYkeP83RPXWyBbyO-c`

### Шаг 4: Настройка запуска
1. Перейдите в "Settings"
2. В "Start Command" укажите: `python bot.py`
3. Railway автоматически определит Python

### Шаг 5: Деплой
1. Нажмите "Deploy"
2. Дождитесь завершения деплоя
3. Бот запустится автоматически!

---

## Установка на Render.com

### Шаг 1: Регистрация
1. Зайдите на https://render.com
2. Зарегистрируйтесь через GitHub

### Шаг 2: Создание Web Service
1. Нажмите "New +" → "Web Service"
2. Подключите ваш GitHub репозиторий
3. Настройки:
   - **Name**: `telegram-bot`
   - **Environment**: `Python 3`
   - **Build Command**: `pip install -r requirements.txt`
   - **Start Command**: `python bot.py`

### Шаг 3: Переменные окружения
1. В "Environment" добавьте:
   - `BOT_TOKEN` = `8434619215:AAEQG1MdCKv2ttDZNWYkeP83RPXWyBbyO-c`

### Шаг 4: Деплой
1. Нажмите "Create Web Service"
2. Дождитесь деплоя
3. Бот запустится!

---

## Подготовка файлов для GitHub

### Создайте файл `.gitignore`:
```
__pycache__/
*.pyc
*.db
*.json
.env
bot_config.json
anon_bot.db
```

### Обновите bot.py для работы с переменными окружения:

В начале файла `bot.py` найдите строку с токеном и замените на:
```python
import os

# Токен вашего бота (из переменной окружения или напрямую)
API_TOKEN = os.getenv('BOT_TOKEN', '8434619215:AAEQG1MdCKv2ttDZNWYkeP83RPXWyBbyO-c')
```

---

## Быстрая установка через GitHub

### 1. Создайте репозиторий на GitHub
- Зайдите на https://github.com
- Создайте новый репозиторий
- Назовите его, например: `telegram-anon-bot`

### 2. Загрузите файлы
```bash
git init
git add bot.py requirements.txt .gitignore
git commit -m "Initial commit"
git remote add origin https://github.com/ВАШ_USERNAME/telegram-anon-bot.git
git push -u origin main
```

### 3. Подключите к Railway/Render
- Следуйте инструкциям выше для выбранного хостинга

---

## Альтернатива: Локальный запуск

Если у вас есть компьютер, который всегда включен:

### Windows:
1. Установите Python
2. Откройте командную строку в папке с ботом
3. Запустите: `python bot.py`
4. Оставьте окно открытым

### Linux/Mac:
1. Установите Python
2. Используйте `screen` или `tmux`:
   ```bash
   screen -S bot
   python3 bot.py
   # Нажмите Ctrl+A, затем D для отключения
   ```

---

## Рекомендация

**Лучший вариант: Railway.app**
- Проще всего настроить
- Не блокирует Telegram
- Бесплатный план достаточен для бота
- Автоматический деплой из GitHub

