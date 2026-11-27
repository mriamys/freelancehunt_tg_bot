import asyncio
import html
import re
from typing import Optional, Tuple

from aiogram import F, Router
from aiogram.exceptions import TelegramBadRequest
from aiogram.types import CallbackQuery

from api.freelancehunt import FreelancehuntAPI, build_ai_project_text
from api.gemini import AIProposal, format_proposal_for_telegram, gemini_service
from bot.keyboards import bid_draft_keyboard
from database.storage import create_bid_draft, get_bid_draft, update_bid_draft
from utils.logger import logger

router = Router()
fh_api = FreelancehuntAPI()


def _extract_project_id_and_url(callback: CallbackQuery) -> Tuple[Optional[int], str]:
    project_id: Optional[int] = None
    data = callback.data or ""
    if data.startswith("apply_ai:"):
        raw_id = data.split(":", 1)[1].strip()
        if raw_id.isdigit():
            project_id = int(raw_id)

    project_url = ""
    markup = getattr(callback.message, "reply_markup", None)
    if markup and getattr(markup, "inline_keyboard", None):
        for row in markup.inline_keyboard:
            for btn in row:
                btn_url = getattr(btn, "url", None) or ""
                if "freelancehunt.com/project/" in btn_url:
                    project_url = btn_url
                    if project_id is None:
                        m = re.search(r"/(\d+)\.html", btn_url)
                        if m:
                            project_id = int(m.group(1))
                    break
            if project_url:
                break

    if project_id is not None and not project_url:
        project_url = f"https://freelancehunt.com/project/view/{project_id}.html"
    return project_id, project_url


def _draft_to_proposal(draft) -> AIProposal:
    return AIProposal(
        bid_text=draft.comment,
        recommended_budget=draft.amount,
        currency=draft.currency,
        recommended_days=draft.days,
        complexity=draft.complexity,
        relevance=draft.relevance,
        verdict=draft.verdict,
        antigravity_solution=draft.antigravity_solution,
        model_used=draft.model_used,
    )


def _adjust_amount(current: int, currency: str, pct: int) -> int:
    cur = (currency or "UAH").upper()
    raw = current * (1.0 + pct / 100.0)
    if cur == "UAH":
        step = 50
        rounded = int(round(raw / step) * step)
        if rounded == current:
            rounded = current + (step if pct > 0 else -step)
        return max(500, rounded)
    step = 5
    rounded = int(round(raw / step) * step)
    if rounded == current:
        rounded = current + (step if pct > 0 else -step)
    return max(10, rounded)


@router.callback_query((F.data == "apply_ai") | F.data.startswith("apply_ai:"))
async def handle_apply_ai(callback: CallbackQuery):
    await callback.answer("⏳ Анализирую проект и готовлю отклик...")

    project_id, project_url = _extract_project_id_and_url(callback)
    fallback_text = callback.message.text or callback.message.caption or ""

    budget_amount: Optional[int] = None
    currency = "UAH"
    safe_type: Optional[str] = None
    project_text = fallback_text

    if project_id is not None:
        details = await asyncio.to_thread(fh_api.get_project_details, project_id)
        if details:
            project_text, budget_amount, currency, safe_type = build_ai_project_text(details)
            title = (details.get("attributes") or {}).get("name", "")
            if title and not project_url.endswith(f"/{project_id}.html"):
                project_url = fh_api.get_project_link(project_id, title)

    proposal = await gemini_service.generate_proposal(
        project_text, budget_amount=budget_amount, currency=currency
    )
    if proposal.error:
        await callback.message.reply(f"❌ {html.escape(proposal.error)}")
        return

    msg_text = format_proposal_for_telegram(proposal, safe_type)
    if project_id is None:
        await callback.message.reply(msg_text)
        return

    draft_id = await create_bid_draft(
        project_id=project_id,
        project_url=project_url,
        comment=proposal.bid_text,
        amount=proposal.recommended_budget,
        currency=proposal.currency,
        days=proposal.recommended_days,
        safe_type=safe_type,
        complexity=proposal.complexity,
        relevance=proposal.relevance,
        verdict=proposal.verdict,
        antigravity_solution=proposal.antigravity_solution,
        model_used=proposal.model_used,
    )
    kb = bid_draft_keyboard(
        draft_id=draft_id,
        project_id=project_id,
        project_url=project_url,
        amount=proposal.recommended_budget,
        currency=proposal.currency,
        days=proposal.recommended_days,
        sent=False,
    )
    await callback.message.reply(msg_text, reply_markup=kb)


@router.callback_query(F.data.startswith("bid_adj:"))
async def handle_bid_adjust(callback: CallbackQuery):
    parts = (callback.data or "").split(":")
    if len(parts) != 4:
        await callback.answer("Некорректная команда", show_alert=True)
        return

    try:
        draft_id = int(parts[1])
        kind = parts[2]
        delta = int(parts[3])
    except ValueError:
        await callback.answer("Некорректные параметры", show_alert=True)
        return

    draft = await get_bid_draft(draft_id)
    if draft is None:
        await callback.answer("Черновик не найден", show_alert=True)
        return
    if draft.status == "sent":
        await callback.answer("✅ Отклик уже отправлен", show_alert=True)
        return

    new_amount = draft.amount
    new_days = draft.days
    if kind == "b":
        new_amount = _adjust_amount(draft.amount, draft.currency, delta)
    elif kind == "d":
        new_days = max(1, min(60, draft.days + delta))

    updated = await update_bid_draft(draft_id, amount=new_amount, days=new_days)
    if updated is None:
        await callback.answer("Не удалось обновить черновик", show_alert=True)
        return

    proposal = _draft_to_proposal(updated)
    new_text = format_proposal_for_telegram(proposal, updated.safe_type)
    new_kb = bid_draft_keyboard(
        draft_id=updated.id,
        project_id=updated.project_id,
        project_url=updated.project_url,
        amount=updated.amount,
        currency=updated.currency,
        days=updated.days,
        sent=False,
    )
    try:
        await callback.message.edit_text(new_text, reply_markup=new_kb)
    except TelegramBadRequest as exc:
        if "message is not modified" not in str(exc).lower():
            logger.warning(f"edit_text failed on bid_adj: {exc}")

    await callback.answer(f"Обновлено: {updated.amount} {updated.currency} · {updated.days} дн.")


@router.callback_query(F.data.startswith("send_bid:"))
async def handle_send_bid(callback: CallbackQuery):
    raw_id = (callback.data or "").split(":", 1)[1].strip()
    if not raw_id.isdigit():
        await callback.answer("Некорректный ID черновика", show_alert=True)
        return

    draft_id = int(raw_id)
    draft = await get_bid_draft(draft_id)
    if draft is None:
        await callback.answer("Черновик не найден", show_alert=True)
        return
    if draft.status == "sent":
        await callback.answer("✅ Отклик уже отправлен!", show_alert=True)
        return

    await callback.answer("📤 Отправляю отклик на Freelancehunt...")

    ok, msg, _ = await asyncio.to_thread(
        fh_api.submit_bid,
        draft.project_id,
        draft.comment,
        draft.amount,
        draft.currency,
        draft.days,
        draft.safe_type,
    )

    if ok:
        await update_bid_draft(draft.id, status="sent")
        proposal = _draft_to_proposal(draft)
        base_text = format_proposal_for_telegram(proposal, draft.safe_type)
        sent_text = f"{base_text}\n\n✅ <b>Отклик отправлен на Freelancehunt!</b>"
        if len(sent_text) > 4096:
            sent_text = "✅ <b>Отклик отправлен на Freelancehunt!</b>\n\n" + base_text[:3950]
        sent_kb = bid_draft_keyboard(
            draft_id=draft.id,
            project_id=draft.project_id,
            project_url=draft.project_url,
            amount=draft.amount,
            currency=draft.currency,
            days=draft.days,
            sent=True,
        )
        try:
            await callback.message.edit_text(sent_text, reply_markup=sent_kb)
        except TelegramBadRequest as exc:
            logger.warning(f"edit_text failed after send_bid: {exc}")
            await callback.message.reply("✅ <b>Отклик отправлен на Freelancehunt!</b>")
    else:
        await callback.message.reply(f"❌ <b>Ошибка отправки:</b> {html.escape(msg)}")


@router.callback_query(F.data == "bid_noop")
async def handle_bid_noop(callback: CallbackQuery):
    await callback.answer("Отклик уже отправлен ✅")
