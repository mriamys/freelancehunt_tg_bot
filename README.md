<p align="center">
  <b>🇬🇧 English</b> • <a href="README.ru.md">🇷🇺 Русский</a> • <a href="README.uk.md">🇺🇦 Українська</a>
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

## Overview

**Freelancehunt AI Assistant Bot** is an asynchronous Telegram bot that monitors newly published projects on **Freelancehunt**, enriches them with employer ratings, generates personalized bid proposals and technical implementation plans via **Google Gemini AI**, and lets you adjust parameters and submit bids directly from Telegram.

## Features

- **Real-time Project Monitoring**: Polls the Freelancehunt API v2 (`GET /projects?sort_field=created&limit=20`) every 30 seconds and posts unseen projects to a target Telegram channel or chat.
- **Employer Reputation Lookup**: Fetches employer rating and positive/negative review counts for each newly discovered project.
- **AI Proposal & Technical Analysis**: Uses Google Gemini REST API to evaluate task complexity (1–5), relevance (1–5), recommended budget/timeline, a short verdict, a personalized bid draft matching the project's language (UA/RU/EN), and a step-by-step technical plan.
- **Multi-Key & Multi-Model Rotation**: Cycles through comma-separated `GEMINI_KEYS` (automatically skipping invalid keys) and falls back across configured `GEMINI_MODELS` (or built-in defaults).
- **Interactive Bid Draft Management**: Inline Telegram buttons allow adjusting the bid budget (`-15%` / `+15%`), changing the timeline (`-1d` / `+1d`), regenerating a new AI variant, or submitting the bid directly to Freelancehunt (`POST /projects/{id}/bids`).
- **Personalized Profile (`bio.py`)**: Incorporates freelancer specialization, core skills, writing style examples, and relevant portfolio links into the Gemini prompt.
- **Automatic Database Cleanup**: Stores sent project IDs and bid drafts in SQLite (`bot_data.db`) and removes records older than 30 days once every 24 hours.

## Interactive Workflow & Controls

When a new project card is posted to `CHAT_ID`, it includes two inline buttons:

| Button | Action |
| :--- | :--- |
| `🔗 Открыть на сайте` | Opens the project page on Freelancehunt |
| `🤖 Хочу откликнуться (AI)` | Fetches full project details, generates an AI proposal, and saves a bid draft |

On the generated bid draft message, additional inline controls are attached:

| Button | Action |
| :--- | :--- |
| `🚀 Отправить отклик (...)` | Submits the bid to Freelancehunt via API |
| `💰 -15%` / `💰 +15%` | Adjusts the proposed budget in rounded steps |
| `⏱ -1д` / `⏱ +1д` | Adjusts the proposed timeline (1–60 days) |
| `🔄 Другой вариант` | Generates a fresh AI proposal draft |
| `🔗 На сайт` | Opens the project URL on Freelancehunt |

## Tech Stack

- **Language**: Python 3.11+
- **Telegram Framework**: `aiogram` 3.10.0
- **Database**: `SQLAlchemy` 2.0.31 + `aiosqlite` 0.20.0 (SQLite `bot_data.db`)
- **HTTP & Retries**: `aiohttp` (with `requests` sync fallback), `tenacity`
- **Config & Utilities**: `pydantic-settings`, `python-dotenv`, `transliterate`
- **Containerization & CI/CD**: Docker, Docker Compose, GitHub Actions SSH deploy

## Setup, Environment & Deployment

### 1. Configure Environment Variables

Copy [`.env.example`](.env.example) to `.env` and fill in your credentials:

| Variable | Required | Default | Description |
| :--- | :---: | :--- | :--- |
| `FH_TOKEN` | Yes | — | Freelancehunt API v2 Bearer token |
| `BOT_TOKEN` | Yes | — | Telegram bot token from `@BotFather` |
| `CHAT_ID` | Yes | — | Target Telegram chat or channel ID (e.g. `-100xxxxxxxxxx`) |
| `GEMINI_KEYS` | Yes | — | Comma-separated Google Gemini API keys |
| `GEMINI_MODELS` | No | Built-in list | Comma-separated Gemini model IDs (defaults to `gemini-3-flash-preview`, `gemini-2.5-flash`, `gemini-3.5-flash-lite`, `gemini-2.5-flash-lite`) |

Customize [`bio.py`](bio.py) with your own freelancer profile, skills, response style examples, and portfolio URLs before running.

### 2. Run with Docker Compose (Recommended)

Ensure the external Docker network `bots-net` exists (or adjust `docker-compose.yml` for your setup):

```bash
docker network create bots-net
docker compose up -d --build
```

### 3. Run Locally

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
python main.py
```

## Project Structure

```text
freelancehunt_tg_bot/
├── .github/workflows/
│   └── deploy.yml          # Automated SSH deployment on push to main
├── api/
│   ├── freelancehunt.py    # Freelancehunt API v2 client & bid submission
│   └── gemini.py           # Gemini AI client, prompt builder & key/model rotation
├── bot/
│   ├── handlers.py         # Callback handlers for AI drafts, adjustments & bids
│   ├── keyboards.py        # Inline keyboard builders
│   └── layouts.py          # Telegram HTML message formatters
├── database/
│   ├── models.py           # SQLAlchemy models (SentProject, BidDraft)
│   └── storage.py          # Async SQLite CRUD & 30-day cleanup
├── services/
│   ├── cleaner.py          # Daily background cleanup task
│   └── monitor.py          # 30-second project polling loop
├── utils/
│   └── logger.py           # Console & file logger (logs/bot.log)
├── bio.py                  # Freelancer profile & portfolio context for AI prompts
├── config.py               # Pydantic settings loader (.env)
├── main.py                 # Application entry point
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
├── .env.example
├── LICENSE
└── NOTICE
```

## License & Attribution

This project is licensed under the **Apache License, Version 2.0** — see the [LICENSE](LICENSE) and [NOTICE](NOTICE) files for details.

Originally created by **mriamys**: [https://github.com/mriamys/freelancehunt_tg_bot](https://github.com/mriamys/freelancehunt_tg_bot).

If you find this project useful, please consider **forking** it on GitHub, preserving attribution in [NOTICE](NOTICE), and linking back to the original repository.
