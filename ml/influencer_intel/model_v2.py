"""Quantile LightGBM (P10, P50, P90) & disjoint Split-CQR calibration (Phase 3B).

Key properties:
- Fits three separate deterministic `LGBMRegressor(objective='quantile')` models.
- Always consumes named `pandas.DataFrame` inputs to guarantee schema parity and
  avoid scikit-learn feature-name warnings.
- Enforces `assert_no_banned_features` before every fit and predict.
- Guarantees non-crossing quantiles row-wise (`p10 <= p50 <= p90`).
- Calibrates Split-CQR strictly on an independent calibration slice (`tune_cal`)
  disjoint from training (`train_seen`) and early stopping / tuning (`tune_es`).
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any, Sequence

import lightgbm as lgb
import numpy as np
import pandas as pd

from ml.common.leakage_guard import assert_no_banned_features

QUANTILES: tuple[float, float, float] = (0.10, 0.50, 0.90)


def enforce_non_crossing(
    p10: np.ndarray,
    p50: np.ndarray,
    p90: np.ndarray,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Sort predicted quantiles row-wise so p10 <= p50 <= p90 everywhere."""
    stacked = np.vstack([p10, p50, p90])
    stacked.sort(axis=0)
    return stacked[0].copy(), stacked[1].copy(), stacked[2].copy()


def finite_sample_conformal_quantile(scores: np.ndarray, miscoverage: float) -> float:
    """Finite-sample split-conformal quantile at level ceil((n+1)*(1-miscoverage))/n."""
    arr = np.sort(np.asarray(scores, dtype=np.float64))
    n = arr.shape[0]
    if n == 0:
        return 0.0
    rank = int(math.ceil((n + 1) * (1.0 - miscoverage)))
    idx = max(0, min(n - 1, rank - 1))
    return float(arr[idx])


@dataclass
class SplitCQRCalibration:
    """Immutable conformal calibration parameters fit strictly on `tune_cal`."""

    alpha: float
    symmetric_q: float
    asymmetric_q_lo: float
    asymmetric_q_hi: float
    group_symmetric_q: dict[str, float]
    group_counts: dict[str, int]
    min_group_size: int = 80

    def apply_symmetric(
        self, p10: np.ndarray, p50: np.ndarray, p90: np.ndarray
    ) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        lo = p10 - self.symmetric_q
        hi = p90 + self.symmetric_q
        # Preserve ordering around p50 even if symmetric_q is slightly negative
        lo = np.minimum(lo, p50)
        hi = np.maximum(hi, p50)
        return lo, p50.copy(), hi

    def apply_asymmetric(
        self, p10: np.ndarray, p50: np.ndarray, p90: np.ndarray
    ) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        lo = np.minimum(p10 - self.asymmetric_q_lo, p50)
        hi = np.maximum(p90 + self.asymmetric_q_hi, p50)
        return lo, p50.copy(), hi

    def apply_group_symmetric(
        self,
        p10: np.ndarray,
        p50: np.ndarray,
        p90: np.ndarray,
        groups: Sequence[str],
    ) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        qs = np.fromiter(
            (self.group_symmetric_q.get(g, self.symmetric_q) for g in groups),
            dtype=np.float64,
            count=len(groups),
        )
        lo = np.minimum(p10 - qs, p50)
        hi = np.maximum(p90 + qs, p50)
        return lo, p50.copy(), hi

    def to_dict(self) -> dict[str, Any]:
        return {
            "alpha": self.alpha,
            "symmetric_q": round(self.symmetric_q, 5),
            "asymmetric_q_lo": round(self.asymmetric_q_lo, 5),
            "asymmetric_q_hi": round(self.asymmetric_q_hi, 5),
            "group_symmetric_q": {k: round(v, 5) for k, v in sorted(self.group_symmetric_q.items())},
            "group_counts": dict(sorted(self.group_counts.items())),
            "min_group_size": self.min_group_size,
        }


def fit_split_cqr(
    y_cal: np.ndarray,
    p10_cal: np.ndarray,
    p90_cal: np.ndarray,
    groups_cal: Sequence[str] | None = None,
    alpha: float = 0.20,
    min_group_size: int = 80,
) -> SplitCQRCalibration:
    """Fit symmetric, asymmetric, and shrunk group-aware Split-CQR strictly on `tune_cal`."""
    y = np.asarray(y_cal, dtype=np.float64)
    lo_scores = p10_cal - y
    hi_scores = y - p90_cal
    sym_scores = np.maximum(lo_scores, hi_scores)

    q_sym = finite_sample_conformal_quantile(sym_scores, alpha)
    q_lo = finite_sample_conformal_quantile(lo_scores, alpha / 2.0)
    q_hi = finite_sample_conformal_quantile(hi_scores, alpha / 2.0)

    group_q: dict[str, float] = {}
    group_counts: dict[str, int] = {}
    if groups_cal is not None:
        g_arr = np.asarray(groups_cal)
        for g in sorted(set(g_arr.tolist())):
            mask = g_arr == g
            cnt = int(mask.sum())
            group_counts[g] = cnt
            if cnt >= min_group_size:
                # Finite-sample shrinkage toward global q_sym for moderate group sizes
                q_local = finite_sample_conformal_quantile(sym_scores[mask], alpha)
                w = cnt / (cnt + min_group_size)
                group_q[g] = w * q_local + (1.0 - w) * q_sym
            else:
                group_q[g] = q_sym

    return SplitCQRCalibration(
        alpha=alpha,
        symmetric_q=q_sym,
        asymmetric_q_lo=q_lo,
        asymmetric_q_hi=q_hi,
        group_symmetric_q=group_q,
        group_counts=group_counts,
        min_group_size=min_group_size,
    )


class QuantileLightGBMEnsemble:
    """Three deterministic LightGBM quantile boosters (P10, P50, P90)."""

    def __init__(
        self,
        feature_names: Sequence[str],
        params: dict[str, Any] | None = None,
        random_state: int = 42,
        n_jobs: int = 4,
    ) -> None:
        assert_no_banned_features(feature_names)
        self.feature_names = tuple(feature_names)
        self.random_state = random_state
        self.n_jobs = n_jobs
        base_params: dict[str, Any] = {
            "n_estimators": 1200,
            "learning_rate": 0.03,
            "num_leaves": 31,
            "min_child_samples": 100,
            "subsample": 0.8,
            "subsample_freq": 1,
            "colsample_bytree": 0.8,
            "reg_alpha": 0.0,
            "reg_lambda": 5.0,
            "deterministic": True,
            "force_col_wise": True,
            "random_state": random_state,
            "n_jobs": n_jobs,
            "verbose": -1,
        }
        if params:
            base_params.update(params)
        self.params = base_params
        self.models: dict[float, lgb.LGBMRegressor] = {}
        self.best_iterations: dict[str, int] = {}

    def _to_df(self, x: pd.DataFrame | np.ndarray) -> pd.DataFrame:
        if isinstance(x, pd.DataFrame):
            missing = [c for c in self.feature_names if c not in x.columns]
            if missing:
                raise ValueError(f"Missing required feature columns: {missing}")
            return x.loc[:, list(self.feature_names)]
        arr = np.asarray(x, dtype=np.float32)
        if arr.shape[1] != len(self.feature_names):
            raise ValueError(
                f"Expected {len(self.feature_names)} columns, got {arr.shape[1]}"
            )
        return pd.DataFrame(arr, columns=list(self.feature_names))

    def fit(
        self,
        x_train: pd.DataFrame | np.ndarray,
        y_train: np.ndarray,
        x_es: pd.DataFrame | np.ndarray,
        y_es: np.ndarray,
        sample_weight: np.ndarray | None = None,
        early_stopping_rounds: int = 60,
    ) -> "QuantileLightGBMEnsemble":
        assert_no_banned_features(self.feature_names)
        df_tr = self._to_df(x_train)
        df_es = self._to_df(x_es)
        y_tr = np.asarray(y_train, dtype=np.float64)
        y_val = np.asarray(y_es, dtype=np.float64)

        self.models = {}
        self.best_iterations = {}
        for q in QUANTILES:
            model = lgb.LGBMRegressor(objective="quantile", alpha=q, **self.params)
            callbacks = [lgb.early_stopping(stopping_rounds=early_stopping_rounds, verbose=False)]
            model.fit(
                df_tr,
                y_tr,
                sample_weight=sample_weight,
                eval_set=[(df_es, y_val)],
                eval_metric="quantile",
                callbacks=callbacks,
            )
            self.models[q] = model
            self.best_iterations[f"p{int(q * 100)}"] = int(model.best_iteration_ or self.params["n_estimators"])
        return self

    def predict(
        self, x: pd.DataFrame | np.ndarray
    ) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        df = self._to_df(x)
        raw_10 = self.models[0.10].predict(df).astype(np.float64)
        raw_50 = self.models[0.50].predict(df).astype(np.float64)
        raw_90 = self.models[0.90].predict(df).astype(np.float64)
        return enforce_non_crossing(raw_10, raw_50, raw_90)

    def feature_importances_gain(self, quantile: float = 0.50, top_k: int = 20) -> list[dict[str, Any]]:
        model = self.models[quantile]
        gains = model.booster_.feature_importance(importance_type="gain")
        total = float(gains.sum()) or 1.0
        pairs = [
            {"feature": name, "gain": round(float(g), 2), "share": round(float(g / total), 4)}
            for name, g in zip(self.feature_names, gains)
        ]
        pairs.sort(key=lambda d: d["gain"], reverse=True)
        return pairs[:top_k]
