from datetime import datetime, timedelta
from typing import Optional

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker

from .models import Base, BidDraft, SentProject
from utils.logger import logger

DATABASE_URL = "sqlite+aiosqlite:///./bot_data.db"

engine = create_async_engine(DATABASE_URL)
AsyncSessionLocal = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


async def init_db():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    logger.info("Database initialized")


async def is_project_sent(project_id: int) -> bool:
    async with AsyncSessionLocal() as session:
        result = await session.execute(
            select(SentProject).where(SentProject.project_id == project_id)
        )
        return result.scalar_one_or_none() is not None


async def save_sent_project(project_id: int):
    async with AsyncSessionLocal() as session:
        new_project = SentProject(project_id=project_id)
        session.add(new_project)
        await session.commit()


async def create_bid_draft(
    project_id: int,
    project_url: str,
    comment: str,
    amount: int,
    currency: str,
    days: int,
    safe_type: Optional[str] = None,
    complexity: int = 3,
    relevance: int = 3,
    verdict: str = "",
    antigravity_solution: str = "",
    model_used: str = "",
) -> int:
    async with AsyncSessionLocal() as session:
        draft = BidDraft(
            project_id=project_id,
            project_url=project_url or "",
            comment=comment,
            amount=amount,
            currency=currency or "UAH",
            days=days,
            safe_type=safe_type,
            complexity=complexity,
            relevance=relevance,
            verdict=verdict or "",
            antigravity_solution=antigravity_solution or "",
            model_used=model_used or "",
            status="draft",
        )
        session.add(draft)
        await session.commit()
        await session.refresh(draft)
        return int(draft.id)


async def get_bid_draft(draft_id: int) -> Optional[BidDraft]:
    async with AsyncSessionLocal() as session:
        result = await session.execute(select(BidDraft).where(BidDraft.id == draft_id))
        return result.scalar_one_or_none()


async def update_bid_draft(draft_id: int, **kwargs) -> Optional[BidDraft]:
    async with AsyncSessionLocal() as session:
        result = await session.execute(select(BidDraft).where(BidDraft.id == draft_id))
        draft = result.scalar_one_or_none()
        if draft is None:
            return None
        for key, value in kwargs.items():
            if hasattr(draft, key):
                setattr(draft, key, value)
        await session.commit()
        await session.refresh(draft)
        return draft


async def clean_old_projects(days: int = 30):
    cutoff = datetime.utcnow() - timedelta(days=days)
    async with AsyncSessionLocal() as session:
        await session.execute(
            delete(SentProject).where(SentProject.created_at < cutoff)
        )
        await session.execute(delete(BidDraft).where(BidDraft.created_at < cutoff))
        await session.commit()
    logger.info(f"Cleaned projects and drafts older than {days} days")
