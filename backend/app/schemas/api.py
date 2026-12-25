"""Pydantic v2 API schemas for Spend It Right (Phase 4)."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator

from ml.common.config import (
    DEFAULT_BUDGET_INR,
    MAX_BUDGET_SHARE_PER_CREATOR,
    MAX_MEGA_CREATORS_PER_PLAN,
    MAX_POSTS_PER_CREATOR,
    MIN_CREATORS_PER_PLAN,
)

RiskTolerance = Literal["conservative", "balanced", "growth"]


class CampaignCreateRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=200)
    brand: str = Field(..., min_length=2, max_length=200)
    goal: str = Field(default="Launch awareness", min_length=2, max_length=200)
    audience_and_topics: str = Field(default="Students; gaming, technology reviews", max_length=1000)
    avoid_content: str = Field(default="Violent or adult content", max_length=500)
    brief_text: str = Field(default="", max_length=4000)
    budget_inr: int = Field(default=DEFAULT_BUDGET_INR, gt=0, le=100_000_000)
    risk_tolerance: RiskTolerance = "balanced"

    # Official challenge constraints are strict defaults; callers cannot weaken them below official limits.
    min_creators: int = Field(default=MIN_CREATORS_PER_PLAN, ge=MIN_CREATORS_PER_PLAN, le=50)
    max_mega_creators: int = Field(default=MAX_MEGA_CREATORS_PER_PLAN, ge=0, le=MAX_MEGA_CREATORS_PER_PLAN)
    max_posts_per_creator: int = Field(default=MAX_POSTS_PER_CREATOR, ge=1, le=MAX_POSTS_PER_CREATOR)
    max_budget_share: float = Field(default=MAX_BUDGET_SHARE_PER_CREATOR, gt=0.0, le=MAX_BUDGET_SHARE_PER_CREATOR)

    @field_validator("name", "brand", "goal")
    @classmethod
    def _strip_non_empty(cls, v: str) -> str:
        s = v.strip()
        if not s:
            raise ValueError("Field cannot be blank or whitespace only.")
        return s


class CampaignResponse(BaseModel):
    id: int
    name: str
    brand: str
    goal: str
    audience_and_topics: str
    avoid_content: str
    brief_text: str
    budget_inr: int
    risk_tolerance: str
    min_creators: int
    max_mega_creators: int
    max_posts_per_creator: int
    max_budget_share: float
    data_label: str
    created_at: datetime
    updated_at: datetime
    latest_revision: int | None = None
    latest_plan_id: int | None = None
    latest_plan_status: str | None = None


class PlanGenerateRequest(BaseModel):
    exclude_creator_ids: list[str] = Field(default_factory=list)
    include_creator_ids: list[str] = Field(default_factory=list)
    exclude_flagged_anomalies: bool = False
    preferred_categories: list[str] = Field(default_factory=list)
    risk_tolerance: RiskTolerance | None = None
    budget_inr_override: int | None = Field(default=None, gt=0, le=100_000_000)


class PlanEditRequest(BaseModel):
    instruction: str = Field(..., min_length=2, max_length=2000)
    # Optional explicit structured overrides (merged deterministically on top of parsed instruction)
    budget_inr: int | None = Field(default=None, gt=0, le=100_000_000)
    risk_tolerance: RiskTolerance | None = None
    exclude_creator_ids: list[str] = Field(default_factory=list)
    include_creator_ids: list[str] = Field(default_factory=list)
    exclude_flagged_anomalies: bool | None = None
    preferred_categories: list[str] | None = None
    max_mega_creators: int | None = Field(default=None, ge=0, le=MAX_MEGA_CREATORS_PER_PLAN)
    min_creators: int | None = Field(default=None, ge=MIN_CREATORS_PER_PLAN, le=50)
    max_posts_per_creator: int | None = Field(default=None, ge=1, le=MAX_POSTS_PER_CREATOR)


class PlanApproveRequest(BaseModel):
    approved_by: str = Field(..., min_length=2, max_length=200)
    expected_revision: int = Field(..., ge=1)
    manager_note: str = Field(default="", max_length=1000)
    confirm_no_real_payment: bool = Field(
        default=True,
        description="Explicit acknowledgment that approval marks the plan only and triggers zero real spending.",
    )


class ApprovalRecordResponse(BaseModel):
    plan_id: int
    approved_revision: int
    approved_by: str
    decision: str
    manager_note: str
    payment_executed: bool
    approved_at: datetime


class PlanResponse(BaseModel):
    id: int
    campaign_id: int
    revision: int
    parent_plan_id: int | None
    status: str
    edit_instruction: str | None
    optimizer_status: str
    budget_inr: int
    total_spend_inr: int
    remaining_budget_inr: int
    budget_utilization_pct: float
    creator_count: int
    total_posts: int
    mega_creator_count: int
    expected_views_p10: float
    expected_views_p50: float
    expected_views_p90: float
    created_at: datetime
    approval: ApprovalRecordResponse | None = None
    diff_from_previous: dict[str, Any] | None = None
    plan: dict[str, Any]


class PlanSummaryItem(BaseModel):
    id: int
    campaign_id: int
    revision: int
    parent_plan_id: int | None
    status: str
    edit_instruction: str | None
    total_spend_inr: int
    budget_inr: int
    creator_count: int
    total_posts: int
    expected_views_p50: float
    created_at: datetime
    approved_by: str | None = None
