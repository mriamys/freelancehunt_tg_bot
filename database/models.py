from datetime import datetime
from sqlalchemy import BigInteger, Column, DateTime, Integer, String, Text
from sqlalchemy.orm import declarative_base

Base = declarative_base()


class SentProject(Base):
    __tablename__ = "sent_projects"

    id = Column(Integer, primary_key=True, autoincrement=True)
    project_id = Column(BigInteger, unique=True, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)


class BidDraft(Base):
    __tablename__ = "bid_drafts"

    id = Column(Integer, primary_key=True, autoincrement=True)
    project_id = Column(BigInteger, index=True, nullable=False)
    project_url = Column(String(512), default="")
    comment = Column(Text, nullable=False)
    amount = Column(Integer, nullable=False)
    currency = Column(String(16), nullable=False, default="UAH")
    days = Column(Integer, nullable=False, default=2)
    safe_type = Column(String(32), nullable=True)
    complexity = Column(Integer, default=3)
    relevance = Column(Integer, default=3)
    verdict = Column(Text, default="")
    antigravity_solution = Column(Text, default="")
    model_used = Column(String(64), default="")
    status = Column(String(20), nullable=False, default="draft")
    created_at = Column(DateTime, default=datetime.utcnow)
