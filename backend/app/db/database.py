"""SQLite persistence layer using SQLAlchemy 2.0 ORM.

Tables:
- `campaigns`: Brand campaign briefs, budgets, constraints, and status.
- `plans`: Exact immutable versioned plan revisions (`v1`, `v2`, ...).
  Every newly created or regenerated revision starts with `status="pending_approval"`.
- `plan_approvals`: Audit log linking an explicit human approval strictly to
  one exact `plan_id` / `revision_number`. Zero real spending or payments occur.
"""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Generator

from sqlalchemy import (
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    create_engine,
    event,
)
from sqlalchemy.orm import (
    DeclarativeBase,
    Mapped,
    Session,
    mapped_column,
    relationship,
    sessionmaker,
)


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


class CampaignORM(Base):
    __tablename__ = "campaigns"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    brand: Mapped[str] = mapped_column(String(200), nullable=False)
    goal: Mapped[str] = mapped_column(String(200), nullable=False, default="Launch awareness")
    audience_and_topics: Mapped[str] = mapped_column(Text, nullable=False, default="")
    avoid_content: Mapped[str] = mapped_column(Text, nullable=False, default="")
    brief_text: Mapped[str] = mapped_column(Text, nullable=False, default="")
    budget_inr: Mapped[int] = mapped_column(Integer, nullable=False)
    risk_tolerance: Mapped[str] = mapped_column(String(32), nullable=False, default="balanced")
    min_creators: Mapped[int] = mapped_column(Integer, nullable=False, default=4)
    max_mega_creators: Mapped[int] = mapped_column(Integer, nullable=False, default=2)
    max_posts_per_creator: Mapped[int] = mapped_column(Integer, nullable=False, default=3)
    max_budget_share: Mapped[float] = mapped_column(Float, nullable=False, default=0.35)
    data_label: Mapped[str] = mapped_column(
        String(64), nullable=False, default="historical_youniverse_2019_demo"
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utc_now, onupdate=_utc_now, nullable=False
    )

    plans: Mapped[list["PlanORM"]] = relationship(
        "PlanORM", back_populates="campaign", cascade="all, delete-orphan", order_by="PlanORM.revision"
    )


class PlanORM(Base):
    __tablename__ = "plans"
    __table_args__ = (UniqueConstraint("campaign_id", "revision", name="uq_campaign_revision"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    campaign_id: Mapped[int] = mapped_column(ForeignKey("campaigns.id", ondelete="CASCADE"), nullable=False, index=True)
    revision: Mapped[int] = mapped_column(Integer, nullable=False)
    parent_plan_id: Mapped[int | None] = mapped_column(ForeignKey("plans.id"), nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="pending_approval")
    edit_instruction: Mapped[str | None] = mapped_column(Text, nullable=True)
    optimizer_status: Mapped[str] = mapped_column(String(64), nullable=False)
    total_spend_inr: Mapped[int] = mapped_column(Integer, nullable=False)
    budget_inr: Mapped[int] = mapped_column(Integer, nullable=False)
    creator_count: Mapped[int] = mapped_column(Integer, nullable=False)
    total_posts: Mapped[int] = mapped_column(Integer, nullable=False)
    mega_creator_count: Mapped[int] = mapped_column(Integer, nullable=False)
    expected_views_p10: Mapped[float] = mapped_column(Float, nullable=False)
    expected_views_p50: Mapped[float] = mapped_column(Float, nullable=False)
    expected_views_p90: Mapped[float] = mapped_column(Float, nullable=False)
    payload_json: Mapped[str] = mapped_column(Text, nullable=False)
    diff_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utc_now, nullable=False)

    campaign: Mapped["CampaignORM"] = relationship("CampaignORM", back_populates="plans")
    approval: Mapped["PlanApprovalORM | None"] = relationship(
        "PlanApprovalORM", back_populates="plan", uselist=False, cascade="all, delete-orphan"
    )


class PlanApprovalORM(Base):
    __tablename__ = "plan_approvals"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    plan_id: Mapped[int] = mapped_column(ForeignKey("plans.id", ondelete="CASCADE"), nullable=False, unique=True)
    approved_revision: Mapped[int] = mapped_column(Integer, nullable=False)
    approved_by: Mapped[str] = mapped_column(String(200), nullable=False)
    decision: Mapped[str] = mapped_column(String(32), nullable=False, default="approved")
    manager_note: Mapped[str] = mapped_column(Text, nullable=False, default="")
    payment_executed: Mapped[bool] = mapped_column(Integer, nullable=False, default=0)  # Always 0!
    approved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utc_now, nullable=False)

    plan: Mapped["PlanORM"] = relationship("PlanORM", back_populates="approval")


def make_engine_and_session(db_url: str) -> tuple[Any, sessionmaker[Session]]:
    """Create SQLAlchemy engine with SQLite foreign-key enforcement."""
    if db_url.startswith("sqlite:///") and ":memory:" not in db_url:
        db_file = Path(db_url.replace("sqlite:///", "", 1))
        db_file.parent.mkdir(parents=True, exist_ok=True)

    connect_args = {"check_same_thread": False} if db_url.startswith("sqlite") else {}
    engine = create_engine(db_url, connect_args=connect_args, future=True)

    if db_url.startswith("sqlite"):
        @event.listens_for(engine, "connect")
        def _set_sqlite_pragma(dbapi_conn: Any, _connection_record: Any) -> None:
            cursor = dbapi_conn.cursor()
            cursor.execute("PRAGMA foreign_keys=ON;")
            cursor.close()

    session_factory = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)
    return engine, session_factory


def init_db(engine: Any) -> None:
    Base.metadata.create_all(bind=engine)


def get_db_session(session_factory: sessionmaker[Session]) -> Generator[Session, None, None]:
    session = session_factory()
    try:
        yield session
    finally:
        session.close()
