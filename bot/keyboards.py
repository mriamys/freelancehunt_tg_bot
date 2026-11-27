from typing import Optional
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup


def project_keyboard(url: str, project_id: Optional[int] = None) -> InlineKeyboardMarkup:
    ai_cb = f"apply_ai:{project_id}" if project_id else "apply_ai"
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="🔗 Открыть на сайте", url=url)],
            [InlineKeyboardButton(text="🤖 Хочу откликнуться (AI)", callback_data=ai_cb)],
        ]
    )


def bid_draft_keyboard(
    draft_id: int,
    project_id: int,
    project_url: str,
    amount: int,
    currency: str,
    days: int,
    sent: bool = False,
) -> InlineKeyboardMarkup:
    if sent:
        rows = [
            [
                InlineKeyboardButton(
                    text=f"✅ Отклик отправлен ({amount} {currency} · {days} дн.)",
                    callback_data="bid_noop",
                )
            ]
        ]
        if project_url:
            rows.append([InlineKeyboardButton(text="🔗 Открыть на сайте", url=project_url)])
        return InlineKeyboardMarkup(inline_keyboard=rows)

    rows = [
        [
            InlineKeyboardButton(
                text=f"🚀 Отправить отклик ({amount} {currency} · {days} дн.)",
                callback_data=f"send_bid:{draft_id}",
            )
        ],
        [
            InlineKeyboardButton(text="💰 -15%", callback_data=f"bid_adj:{draft_id}:b:-15"),
            InlineKeyboardButton(text="💰 +15%", callback_data=f"bid_adj:{draft_id}:b:+15"),
            InlineKeyboardButton(text="⏱ -1д", callback_data=f"bid_adj:{draft_id}:d:-1"),
            InlineKeyboardButton(text="⏱ +1д", callback_data=f"bid_adj:{draft_id}:d:+1"),
        ],
    ]
    last_row = [
        InlineKeyboardButton(text="🔄 Другой вариант", callback_data=f"apply_ai:{project_id}")
    ]
    if project_url:
        last_row.append(InlineKeyboardButton(text="🔗 На сайт", url=project_url))
    rows.append(last_row)
    return InlineKeyboardMarkup(inline_keyboard=rows)
