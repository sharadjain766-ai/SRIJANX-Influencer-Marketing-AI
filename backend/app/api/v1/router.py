"""FastAPI v1 routes for Spend It Right (Phase 4)."""

from __future__ import annotations

import json
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.orm import Session

from backend.app.core.config import EVAL_RESULTS_DIR, settings
from backend.app.db.database import CampaignORM, PlanApprovalORM, PlanORM
from backend.app.schemas.api import (
    ApprovalRecordResponse,
    CampaignCreateRequest,
    CampaignResponse,
    PlanApproveRequest,
    PlanEditRequest,
    PlanGenerateRequest,
    PlanResponse,
    PlanSummaryItem,
)
from backend.app.services.optimizer import OptimizationConstraints
from backend.app.services.planner import apply_manager_edit_to_constraints, generate_campaign_plan

router = APIRouter()


def get_db(request: Request):
    session = request.app.state.session_factory()
    try:
        yield session
    finally:
        session.close()


def get_snapshot(request: Request) -> dict[str, Any]:
    return request.app.state.snapshot


def _campaign_to_response(c: CampaignORM) -> CampaignResponse:
    latest = c.plans[-1] if c.plans else None
    return CampaignResponse(
        id=c.id,
        name=c.name,
        brand=c.brand,
        goal=c.goal,
        audience_and_topics=c.audience_and_topics,
        avoid_content=c.avoid_content,
        brief_text=c.brief_text,
        budget_inr=c.budget_inr,
        risk_tolerance=c.risk_tolerance,
        min_creators=c.min_creators,
        max_mega_creators=c.max_mega_creators,
        max_posts_per_creator=c.max_posts_per_creator,
        max_budget_share=c.max_budget_share,
        data_label=c.data_label,
        created_at=c.created_at,
        updated_at=c.updated_at,
        latest_revision=latest.revision if latest else None,
        latest_plan_id=latest.id if latest else None,
        latest_plan_status=latest.status if latest else None,
    )


def _plan_to_response(p: PlanORM) -> PlanResponse:
    approval = None
    if p.approval is not None:
        approval = ApprovalRecordResponse(
            plan_id=p.approval.plan_id,
            approved_revision=p.approval.approved_revision,
            approved_by=p.approval.approved_by,
            decision=p.approval.decision,
            manager_note=p.approval.manager_note,
            payment_executed=bool(p.approval.payment_executed),
            approved_at=p.approval.approved_at,
        )
    return PlanResponse(
        id=p.id,
        campaign_id=p.campaign_id,
        revision=p.revision,
        parent_plan_id=p.parent_plan_id,
        status=p.status,
        edit_instruction=p.edit_instruction,
        optimizer_status=p.optimizer_status,
        budget_inr=p.budget_inr,
        total_spend_inr=p.total_spend_inr,
        remaining_budget_inr=p.budget_inr - p.total_spend_inr,
        budget_utilization_pct=round(100.0 * p.total_spend_inr / max(1, p.budget_inr), 2),
        creator_count=p.creator_count,
        total_posts=p.total_posts,
        mega_creator_count=p.mega_creator_count,
        expected_views_p10=p.expected_views_p10,
        expected_views_p50=p.expected_views_p50,
        expected_views_p90=p.expected_views_p90,
        created_at=p.created_at,
        approval=approval,
        diff_from_previous=json.loads(p.diff_json) if p.diff_json else None,
        plan=json.loads(p.payload_json),
    )


@router.get("/health")
def health(snapshot: dict[str, Any] = Depends(get_snapshot)) -> dict[str, Any]:
    return {
        "status": "ok",
        "app": settings.app_name,
        "version": settings.app_version,
        "data_label": snapshot["data_label"],
        "creators_loaded": snapshot["creator_count"],
        "trends_loaded": len(snapshot["trends"]),
        "anchor_date": snapshot["anchor_date"],
        "prediction_cutoff_date": snapshot["prediction_cutoff_date"],
        "human_approval_required": True,
        "real_payments_enabled": False,
        "model_provenance": snapshot["model_provenance"],
    }


@router.get("/rate-card")
def get_rate_card() -> dict[str, Any]:
    return {
        "currency": "INR",
        "source": "Official EnCode 2027 rate card (ml/common/config.py)",
        "bands": [
            {
                "band_id": b.band_id,
                "label": b.label,
                "min_followers": b.min_followers,
                "max_followers": b.max_followers,
                "price_per_post_inr": b.price_per_post_inr,
            }
            for b in settings.rate_card
        ],
        "constraints": {
            "min_creators_per_plan": settings.min_creators_per_plan,
            "mega_follower_threshold": settings.mega_follower_threshold,
            "max_mega_creators_per_plan": settings.max_mega_creators_per_plan,
            "max_posts_per_creator": settings.max_posts_per_creator,
            "max_budget_share_per_creator": settings.max_budget_share_per_creator,
        },
    }


@router.get("/creators")
def list_creators(
    category: str | None = Query(default=None),
    price_band: str | None = Query(default=None),
    fit_tier: str | None = Query(default=None),
    risk_level: str | None = Query(default=None),
    exclude_avoid: bool = Query(default=False),
    search: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=624),
    offset: int = Query(default=0, ge=0),
    snapshot: dict[str, Any] = Depends(get_snapshot),
) -> dict[str, Any]:
    items = snapshot["creators"]
    if category:
        items = [c for c in items if c["category_cc"].lower() == category.strip().lower()]
    if price_band:
        items = [c for c in items if c["price_band"] == price_band.strip()]
    if fit_tier:
        items = [c for c in items if c["fit_tier"] == fit_tier.strip()]
    if risk_level:
        items = [c for c in items if c["risk_level"] == risk_level.strip()]
    if exclude_avoid:
        items = [c for c in items if not c["avoid_flag"]]
    if search:
        q = search.strip().lower()
        items = [c for c in items if q in c["name_cc"].lower() or q in c["channel_id"].lower()]

    total = len(items)
    items_sorted = sorted(items, key=lambda c: (-c["fit_score"], -c["pred_views_p50"], c["channel_id"]))
    return {
        "data_label": snapshot["data_label"],
        "total": total,
        "limit": limit,
        "offset": offset,
        "items": items_sorted[offset : offset + limit],
    }


@router.get("/creators/{channel_id}")
def get_creator(channel_id: str, snapshot: dict[str, Any] = Depends(get_snapshot)) -> dict[str, Any]:
    for c in snapshot["creators"]:
        if c["channel_id"] == channel_id:
            return {"data_label": snapshot["data_label"], "creator": c}
    raise HTTPException(status_code=404, detail=f"Creator '{channel_id}' not found.")


@router.get("/trends")
def get_trends(
    limit: int = Query(default=80, ge=1, le=80),
    label: str | None = Query(default=None),
    snapshot: dict[str, Any] = Depends(get_snapshot),
) -> dict[str, Any]:
    items = snapshot["trends"]
    if label:
        items = [t for t in items if t["trend_label"] == label.strip().lower()]
    return {
        "data_label": snapshot["data_label"],
        "anchor_date": snapshot["anchor_date"],
        "total": len(items),
        "items": items[:limit],
        "week5_evaluated_top10": snapshot["week5_emerging_topics"],
    }


@router.get("/evaluation/summary")
def get_evaluation_summary() -> dict[str, Any]:
    out: dict[str, Any] = {"source": "read_only_committed_evaluation_reports"}
    mapping = {
        "phase2_baseline": EVAL_RESULTS_DIR / "phase2_baseline_report.json",
        "phase3b_intel_v2": EVAL_RESULTS_DIR / "phase3_intel_v2_report.json",
        "phase3c_trend_and_auditor": EVAL_RESULTS_DIR / "phase3c_trend_and_auditor_report.json",
    }
    for k, path in mapping.items():
        out[k] = json.loads(path.read_text(encoding="utf-8")) if path.exists() else None
    return out


@router.post("/campaigns", response_model=CampaignResponse, status_code=status.HTTP_201_CREATED)
def create_campaign(req: CampaignCreateRequest, db: Session = Depends(get_db)) -> CampaignResponse:
    c = CampaignORM(
        name=req.name,
        brand=req.brand,
        goal=req.goal,
        audience_and_topics=req.audience_and_topics,
        avoid_content=req.avoid_content,
        brief_text=req.brief_text,
        budget_inr=req.budget_inr,
        risk_tolerance=req.risk_tolerance,
        min_creators=req.min_creators,
        max_mega_creators=req.max_mega_creators,
        max_posts_per_creator=req.max_posts_per_creator,
        max_budget_share=req.max_budget_share,
    )
    db.add(c)
    db.commit()
    db.refresh(c)
    return _campaign_to_response(c)


@router.get("/campaigns", response_model=list[CampaignResponse])
def list_campaigns(db: Session = Depends(get_db)) -> list[CampaignResponse]:
    rows = db.query(CampaignORM).order_by(CampaignORM.id.desc()).all()
    return [_campaign_to_response(c) for c in rows]


@router.get("/campaigns/{campaign_id}", response_model=CampaignResponse)
def get_campaign(campaign_id: int, db: Session = Depends(get_db)) -> CampaignResponse:
    c = db.get(CampaignORM, campaign_id)
    if c is None:
        raise HTTPException(status_code=404, detail=f"Campaign {campaign_id} not found.")
    return _campaign_to_response(c)


@router.post("/campaigns/{campaign_id}/plans", response_model=PlanResponse, status_code=status.HTTP_201_CREATED)
def generate_plan_for_campaign(
    campaign_id: int,
    req: PlanGenerateRequest = PlanGenerateRequest(),
    db: Session = Depends(get_db),
    snapshot: dict[str, Any] = Depends(get_snapshot),
) -> PlanResponse:
    c = db.get(CampaignORM, campaign_id)
    if c is None:
        raise HTTPException(status_code=404, detail=f"Campaign {campaign_id} not found.")

    budget = req.budget_inr_override if req.budget_inr_override is not None else c.budget_inr
    constraints = OptimizationConstraints(
        budget_inr=int(budget),
        min_creators=c.min_creators,
        max_mega_creators=c.max_mega_creators,
        max_posts_per_creator=c.max_posts_per_creator,
        max_budget_share=c.max_budget_share,
        risk_tolerance=req.risk_tolerance or c.risk_tolerance,
        include_creator_ids=tuple(sorted(set(req.include_creator_ids))),
        exclude_creator_ids=tuple(sorted(set(req.exclude_creator_ids))),
        exclude_flagged_anomalies=req.exclude_flagged_anomalies,
        preferred_categories=tuple(req.preferred_categories),
    )

    prev_plan = c.plans[-1] if c.plans else None
    prev_payload = json.loads(prev_plan.payload_json) if prev_plan else None
    next_rev = (prev_plan.revision + 1) if prev_plan else 1

    opt, payload, diff = generate_campaign_plan(
        campaign={"id": c.id, "name": c.name, "brand": c.brand, "goal": c.goal},
        snapshot=snapshot,
        constraints=constraints,
        prev_payload=prev_payload,
        seed=settings.random_seed,
    )
    if not opt.feasible:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={
                "error": "infeasible_campaign_constraints",
                "solver_status": opt.solver_status,
                "message": "No feasible plan satisfies all official constraints. Constraints were NOT relaxed.",
                "reasons": opt.infeasibility_reasons,
                "eligible_pool_size": opt.eligible_pool_size,
            },
        )

    plan_row = PlanORM(
        campaign_id=c.id,
        revision=next_rev,
        parent_plan_id=prev_plan.id if prev_plan else None,
        status="pending_approval",  # ALWAYS pending approval!
        edit_instruction=None,
        optimizer_status=opt.solver_status,
        total_spend_inr=opt.total_spend_inr,
        budget_inr=constraints.budget_inr,
        creator_count=opt.creator_count,
        total_posts=opt.total_posts,
        mega_creator_count=opt.mega_creator_count,
        expected_views_p10=payload["portfolio_uncertainty"]["expected_views_p10"],
        expected_views_p50=payload["portfolio_uncertainty"]["expected_views_p50"],
        expected_views_p90=payload["portfolio_uncertainty"]["expected_views_p90"],
        payload_json=json.dumps(payload),
        diff_json=json.dumps(diff) if diff else None,
    )
    db.add(plan_row)
    db.commit()
    db.refresh(plan_row)
    return _plan_to_response(plan_row)


@router.get("/campaigns/{campaign_id}/plans", response_model=list[PlanSummaryItem])
def list_campaign_plans(campaign_id: int, db: Session = Depends(get_db)) -> list[PlanSummaryItem]:
    c = db.get(CampaignORM, campaign_id)
    if c is None:
        raise HTTPException(status_code=404, detail=f"Campaign {campaign_id} not found.")
    return [
        PlanSummaryItem(
            id=p.id,
            campaign_id=p.campaign_id,
            revision=p.revision,
            parent_plan_id=p.parent_plan_id,
            status=p.status,
            edit_instruction=p.edit_instruction,
            total_spend_inr=p.total_spend_inr,
            budget_inr=p.budget_inr,
            creator_count=p.creator_count,
            total_posts=p.total_posts,
            expected_views_p50=p.expected_views_p50,
            created_at=p.created_at,
            approved_by=p.approval.approved_by if p.approval else None,
        )
        for p in c.plans
    ]


@router.get("/plans/{plan_id}", response_model=PlanResponse)
def get_plan(plan_id: int, db: Session = Depends(get_db)) -> PlanResponse:
    p = db.get(PlanORM, plan_id)
    if p is None:
        raise HTTPException(status_code=404, detail=f"Plan {plan_id} not found.")
    return _plan_to_response(p)


@router.post("/plans/{plan_id}/edit", response_model=PlanResponse, status_code=status.HTTP_201_CREATED)
def edit_and_regenerate_plan(
    plan_id: int,
    req: PlanEditRequest,
    db: Session = Depends(get_db),
    snapshot: dict[str, Any] = Depends(get_snapshot),
) -> PlanResponse:
    base_plan = db.get(PlanORM, plan_id)
    if base_plan is None:
        raise HTTPException(status_code=404, detail=f"Plan {plan_id} not found.")
    campaign = base_plan.campaign
    prev_payload = json.loads(base_plan.payload_json)
    prev_constraints = prev_payload["constraints_used"]

    explicit_overrides = {
        "budget_inr": req.budget_inr,
        "risk_tolerance": req.risk_tolerance,
        "exclude_creator_ids": req.exclude_creator_ids,
        "include_creator_ids": req.include_creator_ids,
        "exclude_flagged_anomalies": req.exclude_flagged_anomalies,
        "preferred_categories": req.preferred_categories,
        "max_mega_creators": req.max_mega_creators,
        "min_creators": req.min_creators,
        "max_posts_per_creator": req.max_posts_per_creator,
    }
    new_constraints, parser_meta = apply_manager_edit_to_constraints(
        prev_constraints=prev_constraints,
        instruction=req.instruction,
        explicit_overrides=explicit_overrides,
        known_creators=snapshot["creators"],
    )

    opt, payload, diff = generate_campaign_plan(
        campaign={"id": campaign.id, "name": campaign.name, "brand": campaign.brand, "goal": campaign.goal},
        snapshot=snapshot,
        constraints=new_constraints,
        edit_instruction=req.instruction,
        parser_meta=parser_meta,
        prev_payload=prev_payload,
        seed=settings.random_seed,
    )
    if not opt.feasible:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={
                "error": "infeasible_edit_constraints",
                "solver_status": opt.solver_status,
                "message": "Edited constraints cannot satisfy all official rules. Previous plan revision remains intact.",
                "reasons": opt.infeasibility_reasons,
                "edit_interpretation": parser_meta,
            },
        )

    latest_rev = max(p.revision for p in campaign.plans)
    new_plan = PlanORM(
        campaign_id=campaign.id,
        revision=latest_rev + 1,
        parent_plan_id=base_plan.id,
        status="pending_approval",  # Every edited revision requires fresh approval!
        edit_instruction=req.instruction,
        optimizer_status=opt.solver_status,
        total_spend_inr=opt.total_spend_inr,
        budget_inr=new_constraints.budget_inr,
        creator_count=opt.creator_count,
        total_posts=opt.total_posts,
        mega_creator_count=opt.mega_creator_count,
        expected_views_p10=payload["portfolio_uncertainty"]["expected_views_p10"],
        expected_views_p50=payload["portfolio_uncertainty"]["expected_views_p50"],
        expected_views_p90=payload["portfolio_uncertainty"]["expected_views_p90"],
        payload_json=json.dumps(payload),
        diff_json=json.dumps(diff) if diff else None,
    )
    db.add(new_plan)
    db.commit()
    db.refresh(new_plan)
    return _plan_to_response(new_plan)


@router.post("/plans/{plan_id}/approve", response_model=PlanResponse)
def approve_plan_revision(
    plan_id: int,
    req: PlanApproveRequest,
    db: Session = Depends(get_db),
) -> PlanResponse:
    p = db.get(PlanORM, plan_id)
    if p is None:
        raise HTTPException(status_code=404, detail=f"Plan {plan_id} not found.")
    if not req.confirm_no_real_payment:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Manager must confirm that approval marks the plan only and triggers zero real payments.",
        )
    if p.revision != req.expected_revision:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"Revision mismatch: plan {plan_id} is revision v{p.revision}, "
                f"but approval request specified v{req.expected_revision}."
            ),
        )
    if p.status == "approved":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Plan {plan_id} (v{p.revision}) is already approved.",
        )

    approval = PlanApprovalORM(
        plan_id=p.id,
        approved_revision=p.revision,
        approved_by=req.approved_by.strip(),
        decision="approved",
        manager_note=req.manager_note.strip(),
        payment_executed=False,  # Zero real payments ever!
    )
    p.status = "approved"
    db.add(approval)
    db.commit()
    db.refresh(p)
    return _plan_to_response(p)
