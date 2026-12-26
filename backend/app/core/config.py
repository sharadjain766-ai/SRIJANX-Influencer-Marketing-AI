"""Backend configuration for Spend It Right (reuses official ML constants)."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

from ml.common.config import (
    DEFAULT_BUDGET_INR,
    DEFAULT_RANDOM_SEED,
    MAX_BUDGET_SHARE_PER_CREATOR,
    MAX_MEGA_CREATORS_PER_PLAN,
    MAX_POSTS_PER_CREATOR,
    MEGA_FOLLOWER_THRESHOLD,
    MIN_CREATORS_PER_PLAN,
    PRIMARY_BRIEF,
    RATE_CARD,
)

REPO_ROOT = Path(__file__).resolve().parent.parent.parent.parent
load_dotenv(REPO_ROOT / ".env")

MANIFESTS_DIR = REPO_ROOT / "data" / "manifests"
PROCESSED_DIR = REPO_ROOT / "data" / "processed"
CACHE_DIR = REPO_ROOT / "data" / "cache"
EVAL_RESULTS_DIR = REPO_ROOT / "ml" / "evaluation" / "results"
DEFAULT_DB_PATH = REPO_ROOT / "data" / "spend_it_right.db"


@dataclass(frozen=True)
class Settings:
    app_name: str = "Spend It Right API"
    app_version: str = "0.4.0"
    api_prefix: str = "/api/v1"
    db_url: str = os.getenv("DB_URL", f"sqlite:///{DEFAULT_DB_PATH.as_posix()}")
    random_seed: int = int(os.getenv("RANDOM_SEED", str(DEFAULT_RANDOM_SEED)))
    llm_provider: str = os.getenv("LLM_PROVIDER", "mock").strip().lower()
    llm_model: str = os.getenv("LLM_MODEL", "deterministic-parser-v1").strip()
    gemini_api_key: str = os.getenv("GEMINI_API_KEY", "").strip()
    openai_api_key: str = os.getenv("OPENAI_API_KEY", "").strip()
    cors_origins: tuple[str, ...] = (
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        *(
            origin.strip().rstrip("/")
            for origin in os.getenv("CORS_ORIGINS", "").split(",")
            if origin.strip()
        ),
    )

    # Re-export official EnCode 2027 constants (single source of truth)
    default_budget_inr: int = DEFAULT_BUDGET_INR
    min_creators_per_plan: int = MIN_CREATORS_PER_PLAN
    mega_follower_threshold: int = MEGA_FOLLOWER_THRESHOLD
    max_mega_creators_per_plan: int = MAX_MEGA_CREATORS_PER_PLAN
    max_posts_per_creator: int = MAX_POSTS_PER_CREATOR
    max_budget_share_per_creator: float = MAX_BUDGET_SHARE_PER_CREATOR
    rate_card: tuple = RATE_CARD
    primary_brief: dict = None  # type: ignore[assignment]

    def __post_init__(self) -> None:
        if self.primary_brief is None:
            object.__setattr__(self, "primary_brief", dict(PRIMARY_BRIEF))


settings = Settings()
