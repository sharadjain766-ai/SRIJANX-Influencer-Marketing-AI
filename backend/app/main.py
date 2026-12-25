"""FastAPI application entrypoint for Spend It Right (Phase 4)."""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.app.api.v1.router import router as v1_router
from backend.app.core.config import settings
from backend.app.db.database import init_db, make_engine_and_session
from backend.app.services.data_snapshot import build_planner_snapshot


def create_app(
    db_url: str | None = None,
    snapshot: dict[str, Any] | None = None,
) -> FastAPI:
    effective_db_url = db_url or settings.db_url

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        engine, session_factory = make_engine_and_session(effective_db_url)
        init_db(engine)
        app.state.engine = engine
        app.state.session_factory = session_factory
        app.state.snapshot = snapshot if snapshot is not None else build_planner_snapshot()
        try:
            yield
        finally:
            engine.dispose()

    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description=(
            "EnCode 2027 (IIT Guwahati x Live2.ai) — AI-Powered Influencer Marketing "
            "Budget Planning Backend. Numbers come strictly from trained ML models and "
            "PuLP CBC MILP optimization. Approval triggers zero real payments."
        ),
        lifespan=lifespan,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(settings.cors_origins),
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(v1_router, prefix=settings.api_prefix)
    return app


app = create_app()
