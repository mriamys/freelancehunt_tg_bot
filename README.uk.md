<p align="center">
  <a href="README.md">🇬🇧 English</a> • <a href="README.ru.md">🇷🇺 Русский</a> • <b>🇺🇦 Українська</b>
</p>

<h1 align="center">Freelancehunt AI Assistant Bot</h1>

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.11+-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python 3.11+" />
  <img src="https://img.shields.io/badge/aiogram-3.10-2CA5E0?style=for-the-badge&logo=telegram&logoColor=white" alt="aiogram 3.10" />
  <img src="https://img.shields.io/badge/Google%20Gemini-AI-8E75B2?style=for-the-badge&logo=googlegemini&logoColor=white" alt="Google Gemini AI" />
  <img src="https://img.shields.io/badge/SQLite-SQLAlchemy%20%2B%20aiosqlite-003B57?style=for-the-badge&logo=sqlite&logoColor=white" alt="SQLite" />
  <img src="https://img.shields.io/badge/Docker-Compose-2496ED?style=for-the-badge&logo=docker&logoColor=white" alt="Docker Compose" />
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-Apache--2.0-blue?style=for-the-badge" alt="Apache-2.0 License" /></a>
</p>

## Огляд

**Freelancehunt AI Assistant Bot** — асинхронний Telegram-бот, який відстежує нові проєкти на біржі **Freelancehunt**, додає статистику замовника, генерує персоналізовані відгуки й технічний план реалізації через **Google Gemini AI**, а також дозволяє коригувати бюджет/термін і надсилати ставку на біржу безпосередньо з Telegram.

## Основні можливості

- **Моніторинг проєктів у реальному часі**: опитує Freelancehunt API v2 (`GET /projects?sort_field=created&limit=20`) кожні 30 секунд і надсилає нові замовлення в цільовий Telegram-канал або чат.
- **Статистика замовника**: отримує рейтинг, кількість позитивних і негативних відгуків замовника для кожного нового проєкту.
- **ШІ-аналіз і генерація відгуків**: через Google Gemini REST API оцінює складність задачі (1–5), релевантність (1–5), рекомендований бюджет і термін, формує короткий вердикт, текст відгуку мовою проєкту (UA/RU/EN) та покроковий технічний план.
- **Ротація ключів і моделей Gemini**: перебирає ключі з `GEMINI_KEYS` (автоматично пропускаючи невалідні) та перемикається між моделями з `GEMINI_MODELS` (або вбудованим списком за замовчуванням).
- **Інтерактивне керування чернетками ставок**: inline-кнопки в Telegram дають змогу змінювати бюджет (`-15%` / `+15%`), термін (`-1д` / `+1д`), генерувати інший варіант і надсилати відгук на Freelancehunt (`POST /projects/{id}/bids`).
- **Персоналізація через `bio.py`**: передає в промпт спеціалізацію фрілансера, навички, приклади стилю та релевантні посилання з портфоліо.
- **Автоочищення бази даних**: зберігає надіслані проєкти та чернетки ставок у SQLite (`bot_data.db`) і щодня видаляє записи старші 30 днів.

## Інтерактивне керування

Кожна картка нового проєкту в `CHAT_ID` містить дві кнопки:

| Кнопка | Дія |
| :--- | :--- |
| `🔗 Открыть на сайте` | Відкриває сторінку проєкту на Freelancehunt |
| `🤖 Хочу откликнуться (AI)` | Завантажує деталі проєкту, генерує відгук через Gemini та зберігає чернетку |

На повідомленні зі згенерованим ШІ-відгуком доступні кнопки керування:

| Кнопка | Дія |
| :--- | :--- |
| `🚀 Отправить отклик (...)` | Надсилає відгук на Freelancehunt через API |
| `💰 -15%` / `💰 +15%` | Змінює запропонований бюджет із заокругленням |
| `⏱ -1д` / `⏱ +1д` | Змінює термін виконання (від 1 до 60 днів) |
| `🔄 Другой вариант` | Генерує новий варіант відгуку |
| `🔗 На сайт` | Відкриває проєкт на Freelancehunt |

## Стек технологій

- **Мова**: Python 3.11+
- **Telegram-фреймворк**: `aiogram` 3.10.0
- **База даних**: `SQLAlchemy` 2.0.31 + `aiosqlite` 0.20.0 (SQLite `bot_data.db`)
- **HTTP та повторні спроби**: `aiohttp` (із синхронним фолбеком на `requests`), `tenacity`
- **Конфігурація та утиліти**: `pydantic-settings`, `python-dotenv`, `transliterate`
- **Контейнеризація та CI/CD**: Docker, Docker Compose, деплой через SSH у GitHub Actions

## Встановлення, налаштування та запуск

### 1. Налаштування змінних середовища

Скопіюйте [`.env.example`](.env.example) у `.env` та заповніть значення:

| Змінна | Обов'язкова | За замовчуванням | Опис |
| :--- | :---: | :--- | :--- |
| `FH_TOKEN` | Так | — | Bearer-токен Freelancehunt API v2 |
| `BOT_TOKEN` | Так | — | Токен Telegram-бота від `@BotFather` |
| `CHAT_ID` | Так | — | ID цільового каналу або чату (наприклад, `-100xxxxxxxxxx`) |
| `GEMINI_KEYS` | Так | — | API-ключі Google Gemini через кому |
| `GEMINI_MODELS` | Ні | Вбудований список | Список моделей Gemini через кому (за замовчуванням: `gemini-3-flash-preview`, `gemini-2.5-flash`, `gemini-3.5-flash-lite`, `gemini-2.5-flash-lite`) |

Перед запуском оновіть [`bio.py`](bio.py) під власний профіль фрілансера, навички, приклади стилю та портфоліо.

### 2. Запуск через Docker Compose (рекомендовано)

Переконайтеся, що зовнішня мережа Docker `bots-net` створена (або адаптуйте `docker-compose.yml`):

```bash
docker network create bots-net
docker compose up -d --build
```

### 3. Локальний запуск

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
python main.py
```

## Структура проєкту

```text
freelancehunt_tg_bot/
├── .github/workflows/
│   └── deploy.yml          # Автодеплой через SSH під час push у main
├── api/
│   ├── freelancehunt.py    # Клієнт Freelancehunt API v2 і надсилання ставок
│   └── gemini.py           # Клієнт Gemini AI, промпт і ротація ключів/моделей
├── bot/
│   ├── handlers.py         # Обробники кнопок ШІ-відгуку, правок і надсилання
│   ├── keyboards.py        # Генератори inline-клавіатур
│   └── layouts.py          # Форматування HTML-карток для Telegram
├── database/
│   ├── models.py           # Моделі SQLAlchemy (SentProject, BidDraft)
│   └── storage.py          # Асинхронний CRUD для SQLite та очищення старших 30 днів
├── services/
│   ├── cleaner.py          # Фонове щоденне очищення БД
│   └── monitor.py          # Цикл моніторингу проєктів кожні 30 секунд
├── utils/
│   └── logger.py           # Логування в консоль і файл logs/bot.log
├── bio.py                  # Профіль фрілансера та портфоліо для ШІ-промпту
├── config.py               # Завантаження налаштувань через Pydantic (.env)
├── main.py                 # Точка входу
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
├── .env.example
├── LICENSE
└── NOTICE
```

## Ліцензія та атрибуція

Проєкт розповсюджується за ліцензією **Apache License, Version 2.0** — деталі у файлах [LICENSE](LICENSE) та [NOTICE](NOTICE).

Оригінальний автор — **mriamys**: [https://github.com/mriamys/freelancehunt_tg_bot](https://github.com/mriamys/freelancehunt_tg_bot).

Якщо проєкт став вам у пригоді, зробіть **Fork** на GitHub, збережіть згадку про авторство в [NOTICE](NOTICE) та посилання на оригінальний репозиторій.
