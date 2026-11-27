import html
import re
from typing import Optional, Tuple

import requests
from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)
from transliterate import translit

from config import settings
from utils.logger import logger


def _strip_html(raw: str) -> str:
    text = html.unescape(raw or "")
    text = re.sub(r"<br\s*/?>", "\n", text, flags=re.IGNORECASE)
    text = re.sub(r"</(?:p|div|li|h[1-6])>", "\n", text, flags=re.IGNORECASE)
    text = re.sub(r"<li[^>]*>", "• ", text, flags=re.IGNORECASE)
    text = re.sub(r"<[^>]+>", "", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def build_ai_project_text(project: dict) -> Tuple[str, Optional[int], str, Optional[str]]:
    attrs = project.get("attributes", {})
    title = attrs.get("name", "Без названия")

    budget = attrs.get("budget") or {}
    raw_amount = budget.get("amount")
    budget_amount: Optional[int] = None
    if raw_amount is not None:
        try:
            budget_amount = int(round(float(raw_amount)))
        except (TypeError, ValueError):
            budget_amount = None
    currency = str(budget.get("currency") or "UAH").upper()

    safe_type = attrs.get("safe_type") or None
    skills = [s.get("name", "") for s in (attrs.get("skills") or []) if s.get("name")]
    skills_str = ", ".join(skills) if skills else "Не указаны"

    employer = attrs.get("employer") or {}
    employer_name = (
        f"{employer.get('first_name', '')} {employer.get('last_name', '')}".strip()
        or employer.get("login", "Не указан")
    )

    desc = _strip_html(attrs.get("description") or attrs.get("description_html") or "")
    if len(desc) > 4000:
        desc = desc[:4000] + "\n...[сокращено]"

    budget_str = f"{budget_amount} {currency}" if budget_amount else "Не указан"
    safe_str = safe_type if safe_type else "Без сейфа"

    text = (
        f"Название: {title}\n"
        f"Бюджет: {budget_str}\n"
        f"Сейф: {safe_str}\n"
        f"Категории: {skills_str}\n"
        f"Заказчик: {employer_name}\n\n"
        f"Описание:\n{desc}"
    )
    return text, budget_amount, currency, safe_type


class FreelancehuntAPI:
    def __init__(self):
        self.token = settings.FH_TOKEN
        self.headers = {"Authorization": f"Bearer {self.token}"}
        self.base_url = "https://api.freelancehunt.com/v2"

    @retry(
        retry=retry_if_exception_type(requests.RequestException),
        wait=wait_exponential(multiplier=1, min=4, max=30),
        stop=stop_after_attempt(5),
    )
    def get_new_projects(self, limit: int = 20):
        url = f"{self.base_url}/projects?sort_field=created&limit={limit}"
        try:
            response = requests.get(url, headers=self.headers, timeout=10)
            if response.status_code == 200:
                return response.json().get("data", [])
            logger.error(f"FH API Error: {response.status_code} - {response.text}")
            return []
        except requests.RequestException as e:
            logger.error(f"FH API Connection Error: {e}")
            raise

    def get_project_details(self, project_id: int) -> dict:
        url = f"{self.base_url}/projects/{project_id}"
        try:
            response = requests.get(url, headers=self.headers, timeout=10)
            if response.status_code == 200:
                return response.json().get("data", {})
            logger.warning(
                f"FH get_project_details {project_id} failed: {response.status_code}"
            )
        except Exception as e:
            logger.error(f"Error fetching project {project_id}: {e}")
        return {}

    def get_employer_info(self, employer_id: int):
        url = f"{self.base_url}/employers/{employer_id}"
        try:
            response = requests.get(url, headers=self.headers, timeout=10)
            if response.status_code == 200:
                return response.json().get("data", {}).get("attributes", {})
        except Exception as e:
            logger.error(f"Error fetching employer {employer_id}: {e}")
        return {}

    @staticmethod
    def _parse_fh_error(resp: requests.Response) -> str:
        try:
            body = resp.json()
        except Exception:
            return f"HTTP {resp.status_code}: {resp.text[:250]}"

        err = body.get("error") or {}
        parts = []
        if err.get("detail"):
            parts.append(str(err["detail"]))
        elif err.get("title"):
            parts.append(str(err["title"]))

        info = (err.get("meta") or {}).get("info") or {}
        if isinstance(info, dict):
            for field, msgs in info.items():
                if isinstance(msgs, list):
                    parts.append(f"{field}: {', '.join(str(m) for m in msgs)}")
                else:
                    parts.append(f"{field}: {msgs}")
        return " | ".join(parts) if parts else f"HTTP {resp.status_code}"

    def submit_bid(
        self,
        project_id: int,
        comment: str,
        amount: int,
        currency: str = "UAH",
        days: int = 2,
        safe_type: Optional[str] = None,
        is_hidden: bool = False,
    ) -> Tuple[bool, str, Optional[dict]]:
        cur = (currency or "UAH").strip().upper()
        min_amount = 500 if cur == "UAH" else 1
        clean_comment = (comment or "").strip()
        if not clean_comment:
            return False, "Пустой текст отклика.", None

        payload = {
            "days": max(1, int(days)),
            "budget": {
                "amount": max(min_amount, int(amount)),
                "currency": cur,
            },
            "comment": clean_comment,
            "is_hidden": bool(is_hidden),
        }
        if safe_type:
            payload["safe_type"] = safe_type

        url = f"{self.base_url}/projects/{project_id}/bids"
        headers = {
            **self.headers,
            "Content-Type": "application/json",
            "Accept": "application/json",
        }

        try:
            resp = requests.post(url, json=payload, headers=headers, timeout=15)
            if resp.status_code == 422 and not safe_type and "safe_type" in resp.text.lower():
                payload["safe_type"] = "employer"
                resp = requests.post(url, json=payload, headers=headers, timeout=15)

            data = None
            try:
                data = resp.json()
            except Exception:
                data = None

            if resp.status_code in (200, 201):
                logger.info(
                    f"Bid submitted to project {project_id}: {payload['budget']['amount']} {cur}, {payload['days']}d"
                )
                return True, "Отклик успешно отправлен!", data

            err_msg = self._parse_fh_error(resp)
            logger.warning(
                f"FH submit_bid failed for project {project_id} ({resp.status_code}): {err_msg}"
            )
            return False, err_msg, data
        except requests.RequestException as e:
            logger.error(f"FH submit_bid network error for project {project_id}: {e}")
            return False, f"Ошибка сети: {e}", None

    @staticmethod
    def slugify(text: str) -> str:
        text = translit(text, "ru", reversed=True)
        text = re.sub(r"[^a-zA-Z0-9]+", "-", text.lower())
        text = re.sub(r"-+", "-", text).strip("-")
        return text

    def get_project_link(self, project_id: int, title: str) -> str:
        slug = self.slugify(title)
        return f"https://freelancehunt.com/project/{slug}/{project_id}.html"
