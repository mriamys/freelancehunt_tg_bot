from __future__ import annotations

import asyncio
from dataclasses import dataclass
import html
import json
import re
from typing import List, Optional

import requests

try:
    import aiohttp
except ImportError:  # Phone kiosk environment uses requests only
    aiohttp = None

from bio import BIO
from config import settings
from utils.logger import logger

DEFAULT_MODELS: List[str] = [
    "gemini-3-flash-preview",
    "gemini-2.5-flash",
    "gemini-3.5-flash-lite",
    "gemini-2.5-flash-lite",
]

REQUEST_TIMEOUT_SEC = 25


@dataclass
class AIProposal:
    bid_text: str
    recommended_budget: int
    currency: str
    recommended_days: int
    complexity: int
    relevance: int
    verdict: str
    antigravity_solution: str
    model_used: str = ""
    error: str = ""


def _clamp_int(val: object, low: int, high: int, default: int) -> int:
    try:
        num = int(round(float(str(val).strip())))
    except (TypeError, ValueError):
        return default
    return max(low, min(high, num))


def _clean_plain_bid(text: str) -> str:
    cleaned = html.unescape((text or "").strip())
    cleaned = re.sub(r"<[^>]+>", "", cleaned)
    cleaned = re.sub(r"\*\*(.+?)\*\*", r"\1", cleaned)
    cleaned = re.sub(r"__(.+?)__", r"\1", cleaned)
    cleaned = re.sub(r"`([^`]+)`", r"\1", cleaned)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
    return cleaned.strip()


def _normalize_budget(
    raw_budget: object,
    raw_currency: object,
    default_budget: Optional[int],
    default_currency: str,
) -> tuple[int, str]:
    cur = str(raw_currency or default_currency or "UAH").strip().upper()
    if cur not in {"UAH", "USD", "EUR", "PLN", "GBP", "RUB"}:
        cur = (default_currency or "UAH").strip().upper() or "UAH"

    fallback = default_budget if (default_budget and default_budget > 0) else (1000 if cur == "UAH" else 30)
    try:
        amount = int(round(float(str(raw_budget).replace(" ", "").strip())))
    except (TypeError, ValueError):
        amount = fallback

    min_amount = 500 if cur == "UAH" else 10
    if amount < min_amount:
        amount = max(min_amount, fallback)
    return amount, cur


def _strip_json_fences(raw_text: str) -> str:
    txt = (raw_text or "").strip()
    if txt.startswith("```"):
        txt = re.sub(r"^```(?:json)?\s*", "", txt, flags=re.IGNORECASE)
        txt = re.sub(r"\s*```$", "", txt)
    start = txt.find("{")
    end = txt.rfind("}")
    if start != -1 and end != -1 and end > start:
        txt = txt[start : end + 1]
    return txt.strip()


def _parse_proposal(
    raw_text: str,
    default_budget: Optional[int],
    default_currency: str,
    model_name: str,
) -> Optional[AIProposal]:
    cleaned = _strip_json_fences(raw_text)
    if not cleaned:
        return None
    try:
        data = json.loads(cleaned)
    except json.JSONDecodeError as exc:
        logger.warning(f"Gemini JSON parse error ({model_name}): {exc}")
        return None

    if not isinstance(data, dict):
        return None

    bid_text = _clean_plain_bid(str(data.get("bid_text") or ""))
    if not bid_text:
        return None

    budget, currency = _normalize_budget(
        data.get("recommended_budget"),
        data.get("currency"),
        default_budget,
        default_currency,
    )
    days = _clamp_int(data.get("recommended_days"), 1, 60, 2)
    complexity = _clamp_int(data.get("complexity"), 1, 5, 3)
    relevance = _clamp_int(data.get("relevance"), 1, 5, 3)
    verdict = str(data.get("verdict") or "").strip()
    antigravity_solution = str(data.get("antigravity_solution") or "").strip()

    return AIProposal(
        bid_text=bid_text,
        recommended_budget=budget,
        currency=currency,
        recommended_days=days,
        complexity=complexity,
        relevance=relevance,
        verdict=verdict,
        antigravity_solution=antigravity_solution,
        model_used=model_name,
    )


def format_proposal_for_telegram(
    proposal: AIProposal, safe_type: Optional[str] = None
) -> str:
    stars = "⭐" * proposal.relevance + "☆" * (5 - proposal.relevance)
    safe_label = safe_type or "по умолчанию"
    parts = [
        f"<b>Ваш отклик готов:</b>\n\n<code>{html.escape(proposal.bid_text)}</code>\n\n<i>(Нажмите на текст, чтобы скопировать)</i>",
        (
            f"📊 <b>Оценка:</b> Сложность {proposal.complexity}/5 · Релевантность {stars}\n"
            f"💰 <b>Ставка:</b> {proposal.recommended_budget} {html.escape(proposal.currency)} · "
            f"⏱ <b>Срок:</b> {proposal.recommended_days} дн. · 🛡 <b>Сейф:</b> {html.escape(safe_label)}"
        ),
    ]
    if proposal.verdict:
        parts.append(f"🧭 <b>Вердикт:</b> {html.escape(proposal.verdict)}")
    if proposal.antigravity_solution:
        parts.append(
            f"⚡ <b>Решение через Antigravity:</b>\n{html.escape(proposal.antigravity_solution)}"
        )

    msg = "\n\n".join(parts)
    if len(msg) > 4000:
        msg = msg[:3960] + "\n... [сокращено]"
    return msg


class GeminiService:
    def __init__(self):
        self.keys: List[str] = settings.gemini_keys_list
        self.models: List[str] = settings.gemini_models_list or list(DEFAULT_MODELS)
        self.url_template = (
            "https://generativelanguage.googleapis.com/v1beta/models/{}:generateContent?key={}"
        )
        self._bad_keys: set[str] = set()
        self._key_idx: int = 0

    def _ordered_keys(self) -> List[str]:
        valid = [k for k in self.keys if k not in self._bad_keys]
        if not valid:
            # Reset bad keys cache if every key was marked bad, so temporary blocks recover
            self._bad_keys.clear()
            valid = list(self.keys)
        if not valid:
            return []
        start = self._key_idx % len(valid)
        self._key_idx = (start + 1) % len(valid)
        return valid[start:] + valid[:start]

    @staticmethod
    def _is_invalid_key_error(status: int, err_msg: str) -> bool:
        if status == 403:
            return True
        if status == 400 and (
            "API_KEY_INVALID" in err_msg or "API key not valid" in err_msg
        ):
            return True
        return False

    def _prepare_prompt(
        self,
        project_text: str,
        budget_amount: Optional[int] = None,
        currency: str = "UAH",
    ) -> str:
        skills_str = "\n- ".join(BIO["main_skills"])
        portfolio_str = "\n".join(
            [
                f"- {p['title']} ({p['description']}): {p['url']}"
                for p in BIO["portfolio"]
            ]
        )
        examples_str = "\n".join([f"{i+1}. {ex}" for i, ex in enumerate(BIO["style_examples"])])
        budget_hint = (
            f"{budget_amount} {currency}" if budget_amount else f"Не указан (оцени сам в {currency})"
        )

        return f"""Ты — личный технический ассистент фрилансера {BIO['name']} на бирже Freelancehunt.
Проанализируй проект и верни СТРОГО валидный JSON-объект (без markdown-обёрток) с готовым откликом, оценкой сложности и техническим планом реализации через Antigravity.

ПРОФИЛЬ ФРИЛАНСЕРА:
- Имя: {BIO['name']}
- Профиль: {BIO['profile_url']}
- Специализация: {BIO['specialization']}
- Навыки:
- {skills_str}

Портфолио (вставляй ссылку ТОЛЬКО если кейс реально подходит по смыслу):
{portfolio_str}

ПРИМЕРЫ РЕАЛЬНЫХ ОТКЛИКОВ ДМИТРИЯ (соблюдай именно такой живой, человеческий стиль и подачу!):
{examples_str}

БЮДЖЕТ ПРОЕКТА: {budget_hint}

ПРАВИЛА ДЛЯ ПОЛЕЙ JSON:
1. "bid_text":
   - ЯЗЫК: Строго язык описания проекта (украинский -> СТРОГО українською, русский -> СТРОГО на русском, английский -> English). Никакого суржика и смешивания языков.
   - НАЧАЛО: КАТЕГОРИЧЕСКИ ЗАПРЕЩЕНО здороваться по имени и представляться ("Здравствуйте, меня зовут Дмитрий", "Вітаю, мене звати Дмитро", "Меня зовут...", "Мене звати..."). Всегда начинай сразу с дела: «Готовий допомогти...» (для UA), «Готов помочь...» (для RU) или «Ready to help...» (для EN).
   - АНТИ-ИИ СТИЛЬ (ЖИВОЙ ЧЕЛОВЕК): Пиши максимально просто, коротко и по-человечески (2–3 коротких предложения), как обычный фрилансер в переписке, а не как нейросеть или сопроводительное письмо.
   - ЗАПРЕЩЕННЫЕ ШТАМПЫ: «оперативно», «якісно та в строк», «качественно и в срок», «маю великий досвід», «имею большой опыт», «індивідуальний підхід», «гарантую», «професійно», «з радістю», «с радостью», «буду радий співпраці», «буду рад обсудить детали!», куча восклицательных знаков. Без Markdown, списков и HTML.
   - КОНКРЕТИКА: Сразу зацепи 1–2 конкретные детали из ТЗ (платформа, формат, объём, нюанс задачи), простыми словами добавь подходящий опыт/плюс (рутина, быстрый интернет и Google Диск, OBS, скрипты/ИИ, WordPress/Excel).
   - ВОПРОСЫ ЗАПРЕЩЕНЫ: никогда не задавай вопросов заказчику и не используй знак «?» в отклике — завершай просто коротким предложением обсудить детали («Пишіть, обговоримо» / «Пишите, обсудим»).
   - ПОРТФОЛИО: Вставь ОДНУ реально подходящую ссылку из списка портфолио выше (или {BIO['profile_url']} только для каталогов/наполнения сайтов). Если по теме ничего не подходит — НЕ вставляй ссылки вообще.
2. "recommended_budget" (целое число) и "currency" (строка, например "UAH", "USD", "EUR"):
   - Если бюджет указан заказчиком — бери его (или чуть конкурентнее на 5–10% при крупном бюджете). Минимум для UAH на Freelancehunt — 500.
   - Если бюджет не указан — оцени реалистично в {currency} (не ниже 500 для UAH).
3. "recommended_days" (целое число от 1 до 60): реалистичный срок выполнения.
4. "complexity" (целое число 1..5): оценка сложности самой задачи (1 — простая рутина, 5 — сложная разработка/архитектура).
5. "relevance" (целое число 1..5): насколько задача подходит под профиль Дмитрия и решается с помощью Antigravity.
6. "verdict" (строка на русском, 1–2 коротких предложения): стоит ли брать, в чём главный подвох или риск.
7. "antigravity_solution" (строка на русском):
   - КАТЕГОРИЧЕСКИ ЗАПРЕЩЕНО писать мета-инструкции вроде «откройте Antigravity», «создайте новый чат», «скопируйте ТЗ», «дайте ИИ промпт», «проверьте и отправьте заказчику».
   - Пиши ИМЕННО технический разбор решения через агентскую среду Antigravity (кодинг-агент + терминал + встроенный браузер-агент):
     1) Стек и модули под конкретную задачу (например: Python + Playwright / встроенный браузер-агент Antigravity для сайтов с JS/авторизацией, requests + BeautifulSoup, yt-dlp + ffmpeg, rembg + Pillow, openpyxl/pandas, faster-whisper, WordPress/WooCommerce REST API и т.д.).
     2) Конкретный пайплайн из 3–4 шагов: откуда берутся входные данные -> как скрипт/браузер-агент их обрабатывает и обходит ограничения -> в каком виде формируется и валидируется результат.
     3) Что не автоматизируется (если нужна ручная доработка, капча, доступ заказчика, живой дизайн/съёмка) — скажи честно.
     4) В конце добавь строку «ТЗ для агента: ...» — 1 конкретное предложение, что именно подать в Antigravity (вход -> преобразование -> выход).

ФОРМАТ ОТВЕТА (СТРОГО JSON):
{{
  "bid_text": "...",
  "recommended_budget": 1000,
  "currency": "UAH",
  "recommended_days": 2,
  "complexity": 2,
  "relevance": 5,
  "verdict": "...",
  "antigravity_solution": "..."
}}

ТЕКСТ ПРОЕКТА:
{project_text}"""

    def _build_payload(self, prompt: str) -> dict:
        return {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {
                "temperature": 0.65,
                "responseMimeType": "application/json",
            },
        }

    def generate_proposal_sync(
        self,
        project_text: str,
        budget_amount: Optional[int] = None,
        currency: str = "UAH",
    ) -> AIProposal:
        keys = self._ordered_keys()
        if not keys:
            return AIProposal("", 500, currency, 2, 3, 1, "", "", error="Не заданы GEMINI_KEYS.")

        prompt = self._prepare_prompt(project_text, budget_amount, currency)
        payload = self._build_payload(prompt)
        last_err = "все модели/ключи недоступны"

        for model in self.models:
            for key in keys:
                if key in self._bad_keys:
                    continue
                url = self.url_template.format(model, key)
                try:
                    resp = requests.post(url, json=payload, timeout=REQUEST_TIMEOUT_SEC)
                    if resp.status_code == 200:
                        data = resp.json()
                        raw_text = data["candidates"][0]["content"]["parts"][0]["text"]
                        parsed = _parse_proposal(raw_text, budget_amount, currency, model)
                        if parsed is not None:
                            return parsed
                        last_err = f"{model}: не удалось разобрать JSON ответа"
                        continue

                    try:
                        err_msg = resp.json().get("error", {}).get("message", resp.text[:200])
                    except Exception:
                        err_msg = resp.text[:200]
                    last_err = f"{model} ({resp.status_code}): {err_msg[:120]}"
                    logger.warning(f"Gemini {model} failed ({resp.status_code}): {err_msg[:180]}")

                    if self._is_invalid_key_error(resp.status_code, err_msg):
                        self._bad_keys.add(key)
                        continue
                    if resp.status_code in (404, 503):
                        break  # Model overloaded or unavailable — switch model immediately
                except Exception as exc:
                    last_err = f"{model} ({type(exc).__name__}): {exc}"
                    logger.error(f"Gemini API error on {model}: {type(exc).__name__}: {exc}")
                    break

        return AIProposal(
            "",
            budget_amount or 500,
            currency,
            2,
            3,
            1,
            "",
            "",
            error=f"Не удалось сгенерировать отклик ({last_err}).",
        )

    async def generate_proposal(
        self,
        project_text: str,
        budget_amount: Optional[int] = None,
        currency: str = "UAH",
    ) -> AIProposal:
        if aiohttp is None:
            return await asyncio.to_thread(
                self.generate_proposal_sync, project_text, budget_amount, currency
            )

        keys = self._ordered_keys()
        if not keys:
            return AIProposal("", 500, currency, 2, 3, 1, "", "", error="Не заданы GEMINI_KEYS.")

        prompt = self._prepare_prompt(project_text, budget_amount, currency)
        payload = self._build_payload(prompt)
        last_err = "все модели/ключи недоступны"
        timeout = aiohttp.ClientTimeout(total=REQUEST_TIMEOUT_SEC)

        async with aiohttp.ClientSession(timeout=timeout) as session:
            for model in self.models:
                for key in keys:
                    if key in self._bad_keys:
                        continue
                    url = self.url_template.format(model, key)
                    try:
                        async with session.post(url, json=payload) as resp:
                            if resp.status == 200:
                                data = await resp.json()
                                raw_text = data["candidates"][0]["content"]["parts"][0]["text"]
                                parsed = _parse_proposal(
                                    raw_text, budget_amount, currency, model
                                )
                                if parsed is not None:
                                    return parsed
                                last_err = f"{model}: не удалось разобрать JSON ответа"
                                continue

                            body = await resp.text()
                            try:
                                err_msg = json.loads(body).get("error", {}).get("message", body[:200])
                            except Exception:
                                err_msg = body[:200]
                            last_err = f"{model} ({resp.status}): {err_msg[:120]}"
                            logger.warning(
                                f"Gemini {model} failed ({resp.status}): {err_msg[:180]}"
                            )

                            if self._is_invalid_key_error(resp.status, err_msg):
                                self._bad_keys.add(key)
                                continue
                            if resp.status in (404, 503):
                                break
                    except Exception as exc:
                        last_err = f"{model} ({type(exc).__name__}): {exc}"
                        logger.error(
                            f"Gemini API error on {model}: {type(exc).__name__}: {exc}"
                        )
                        break

        return AIProposal(
            "",
            budget_amount or 500,
            currency,
            2,
            3,
            1,
            "",
            "",
            error=f"Не удалось сгенерировать отклик ({last_err}).",
        )

    async def generate_response(self, project_text: str) -> str:
        proposal = await self.generate_proposal(project_text)
        if proposal.error:
            return f"❌ {proposal.error}"
        return format_proposal_for_telegram(proposal)


gemini_service = GeminiService()
