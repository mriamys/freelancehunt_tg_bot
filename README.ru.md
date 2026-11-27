<p align="center">
  <a href="README.md">🇬🇧 English</a> • <b>🇷🇺 Русский</b> • <a href="README.uk.md">🇺🇦 Українська</a>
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

## Обзор

**Freelancehunt AI Assistant Bot** — асинхронный Telegram-бот, который отслеживает новые проекты на бирже **Freelancehunt**, подгружает статистику заказчика, генерирует персонализированные отклики и технический план решения через **Google Gemini AI**, а также позволяет редактировать ставку/срок и отправлять отклик на биржу прямо из Telegram.

## Основные возможности

- **Мониторинг проектов в реальном времени**: опрашивает Freelancehunt API v2 (`GET /projects?sort_field=created&limit=20`) каждые 30 секунд и отправляет новые заказы в указанный Telegram-чат или канал.
- **Статистика заказчика**: запрашивает рейтинг, количество положительных и отрицательных отзывов заказчика для каждого нового проекта.
- **ИИ-анализ и генерация откликов**: через Google Gemini REST API оценивает сложность задачи (1–5), релевантность (1–5), рекомендуемый бюджет и срок, формирует короткий вердикт, живой текст отклика на языке проекта (UA/RU/EN) и пошаговый план реализации.
- **Ротация ключей и моделей Gemini**: перебирает список ключей из `GEMINI_KEYS` (автоматически исключая невалидные) и переключается между моделями из `GEMINI_MODELS` (или списком моделей по умолчанию).
- **Интерактивное управление черновиками ставок**: inline-кнопки в Telegram позволяют менять бюджет (`-15%` / `+15%`), корректировать срок (`-1д` / `+1д`), перегенерировать вариант отклика и отправлять ставку на Freelancehunt (`POST /projects/{id}/bids`).
- **Персонализация через `bio.py`**: передаёт в промпт специализацию фрилансера, навыки, примеры стиля и релевантные ссылки на портфолио.
- **Автоочистка базы данных**: хранит отправленные проекты и черновики откликов в SQLite (`bot_data.db`) и раз в сутки удаляет записи старше 30 дней.

## Интерактивное управление

Каждая карточка нового проекта в `CHAT_ID` содержит две кнопки:

| Кнопка | Действие |
| :--- | :--- |
| `🔗 Открыть на сайте` | Открывает страницу проекта на Freelancehunt |
| `🤖 Хочу откликнуться (AI)` | Загружает детали проекта, генерирует отклик через Gemini и сохраняет черновик |

На сообщении с готовым ИИ-откликом доступны кнопки управления:

| Кнопка | Действие |
| :--- | :--- |
| `🚀 Отправить отклик (...)` | Отправляет отклик на Freelancehunt через API |
| `💰 -15%` / `💰 +15%` | Изменяет предлагаемый бюджет с округлением |
| `⏱ -1д` / `⏱ +1д` | Изменяет срок выполнения (от 1 до 60 дней) |
| `🔄 Другой вариант` | Генерирует новый вариант отклика |
| `🔗 На сайт` | Открывает проект на Freelancehunt |

## Стек технологий

- **Язык**: Python 3.11+
- **Telegram-фреймворк**: `aiogram` 3.10.0
- **База данных**: `SQLAlchemy` 2.0.31 + `aiosqlite` 0.20.0 (SQLite `bot_data.db`)
- **HTTP и повторные попытки**: `aiohttp` (с синхронным фолбэком на `requests`), `tenacity`
- **Конфигурация и утилиты**: `pydantic-settings`, `python-dotenv`, `transliterate`
- **Контейнеризация и CI/CD**: Docker, Docker Compose, деплой по SSH через GitHub Actions

## Установка, настройка и запуск

### 1. Настройка переменных окружения

Скопируйте [`.env.example`](.env.example) в `.env` и заполните значения:

| Переменная | Обязательна | По умолчанию | Описание |
| :--- | :---: | :--- | :--- |
| `FH_TOKEN` | Да | — | Bearer-токен Freelancehunt API v2 |
| `BOT_TOKEN` | Да | — | Токен Telegram-бота от `@BotFather` |
| `CHAT_ID` | Да | — | ID целевого канала или чата (например, `-100xxxxxxxxxx`) |
| `GEMINI_KEYS` | Да | — | API-ключи Google Gemini через запятую |
| `GEMINI_MODELS` | Нет | Встроенный список | Список моделей Gemini через запятую (по умолчанию: `gemini-3-flash-preview`, `gemini-2.5-flash`, `gemini-3.5-flash-lite`, `gemini-2.5-flash-lite`) |

Перед запуском обновите [`bio.py`](bio.py) под свой профиль фрилансера, навыки, примеры откликов и портфолио.

### 2. Запуск через Docker Compose (рекомендуется)

Убедитесь, что внешняя сеть Docker `bots-net` создана (или адаптируйте `docker-compose.yml`):

```bash
docker network create bots-net
docker compose up -d --build
```

### 3. Локальный запуск

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
python main.py
```

## Структура проекта

```text
freelancehunt_tg_bot/
├── .github/workflows/
│   └── deploy.yml          # Автодеплой по SSH при пуше в main
├── api/
│   ├── freelancehunt.py    # Клиент Freelancehunt API v2 и отправка ставок
│   └── gemini.py           # Клиент Gemini AI, промпт и ротация ключей/моделей
├── bot/
│   ├── handlers.py         # Обработчики кнопок ИИ-отклика, правок и отправки
│   ├── keyboards.py        # Генераторы inline-клавиатур
│   └── layouts.py          # Форматирование HTML-карточек для Telegram
├── database/
│   ├── models.py           # Модели SQLAlchemy (SentProject, BidDraft)
│   └── storage.py          # Асинхронный CRUD для SQLite и очистка старше 30 дней
├── services/
│   ├── cleaner.py          # Фоновая ежедневная очистка БД
│   └── monitor.py          # Цикл мониторинга проектов каждые 30 секунд
├── utils/
│   └── logger.py           # Логирование в консоль и файл logs/bot.log
├── bio.py                  # Профиль фрилансера и портфолио для ИИ-промпта
├── config.py               # Загрузка настроек через Pydantic (.env)
├── main.py                 # Точка входа
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
├── .env.example
├── LICENSE
└── NOTICE
```

## Лицензия и атрибуция

Проект распространяется по лицензии **Apache License, Version 2.0** — подробности в файлах [LICENSE](LICENSE) и [NOTICE](NOTICE).

Оригинальный автор — **mriamys**: [https://github.com/mriamys/freelancehunt_tg_bot](https://github.com/mriamys/freelancehunt_tg_bot).

Если проект оказался полезен, вы можете сделать **Fork** на GitHub, сохранив указание авторства в [NOTICE](NOTICE) и ссылку на оригинальный репозиторий.
