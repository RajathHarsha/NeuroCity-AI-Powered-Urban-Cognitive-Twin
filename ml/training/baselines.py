"""
NeuroCity — Naive forecasting baselines
========================================

Why this file exists
--------------------
The project previously reported "R2 = 0.9864, 98.64% accuracy" as its headline
ML result, with no baseline to compare against. That number was not meaningful
for two reasons:

1. `speed` and `occupancy` were synthesised from the target
   (`occupancy = flow / 8000`, `speed = 120 * (1 - occupancy)`), so
   `speed_lag_1h`, `occupancy_lag_1h` and `flow_lag_1h` were three encodings
   of the same variable. They carried 68.7% of Random Forest importance.

2. Hourly urban traffic is extremely autocorrelated. A model that simply
   repeats the previous hour's value already scores a high R2. Without that
   number on the page, 0.9864 is uninterpretable.

A forecasting result is only interesting relative to the naive alternatives.
These are the standard ones (Hyndman & Athanasopoulos, *Forecasting: Principles
and Practice*, 3rd ed., ch. 5.2):

    persistence (naive)     y_hat[t] = y[t-1]
    seasonal naive          y_hat[t] = y[t-season]        (season = 168h = 1 week)
    drift                   naive plus the average trend over the training window
    historical mean         mean of y grouped by (hour-of-day, day-of-week)

`skill_score` reports the fractional improvement of a model over a baseline.
A positive skill score is the *only* evidence that a learned model is adding
anything. Report it everywhere you report R2.

Usage
-----
    python ml/training/baselines.py

    from ml.training.baselines import evaluate_baselines
    results = evaluate_baselines(y_test, timestamps_test, y_train, ts_train)
"""

from __future__ import annotations

import sys
import json
from pathlib import Path
from typing import Dict, Optional

import numpy as np
import pandas as pd
from loguru import logger

PROJECT_ROOT = Path(__file__).parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from ml.config import EVALUATION_DIR, LOG_FORMAT  # noqa: E402
from ml.utils.metrics import compute_regression_metrics  # noqa: E402

logger.remove()
logger.add(sys.stdout, format=LOG_FORMAT, level="INFO", colorize=True)

SEASON_HOURS = 168  # one week of hourly observations


# ─────────────────────────────────────────────────────────────
# Baseline predictors
# ─────────────────────────────────────────────────────────────

def persistence_forecast(y: np.ndarray, horizon: int = 1) -> np.ndarray:
    """
    Naive / persistence forecast: predict the value `horizon` steps back.

    Returns an array the same length as `y`, with the first `horizon` entries
    set to NaN (no history available). Callers must mask NaNs before scoring.
    """
    y = np.asarray(y, dtype=float)
    out = np.full_like(y, np.nan)
    if horizon < len(y):
        out[horizon:] = y[:-horizon]
    return out


def seasonal_naive_forecast(y: np.ndarray, season: int = SEASON_HOURS) -> np.ndarray:
    """Seasonal naive: predict the value from one full season ago."""
    return persistence_forecast(y, horizon=season)


def drift_forecast(y: np.ndarray, horizon: int = 1) -> np.ndarray:
    """
    Drift method: persistence plus the average per-step change observed so far.

    Uses only past values at every index, so it is leakage-free.
    """
    y = np.asarray(y, dtype=float)
    out = np.full_like(y, np.nan)
    for t in range(horizon, len(y)):
        # Average slope across the history available strictly before t.
        if t >= 2:
            slope = (y[t - 1] - y[0]) / (t - 1)
        else:
            slope = 0.0
        out[t] = y[t - horizon] + slope * horizon
    return out


def historical_mean_forecast(
    y_train: np.ndarray,
    ts_train: pd.Series,
    ts_target: pd.Series,
) -> np.ndarray:
    """
    Climatological baseline: the mean of the training target grouped by
    (hour-of-day, day-of-week).

    This is the honest representation of "the usual pattern for this time of
    week". A model that cannot beat it has learned nothing beyond the calendar.
    """
    ts_train = pd.to_datetime(pd.Series(ts_train).reset_index(drop=True))
    ts_target = pd.to_datetime(pd.Series(ts_target).reset_index(drop=True))

    train_df = pd.DataFrame(
        {
            "y": np.asarray(y_train, dtype=float),
            "hour": ts_train.dt.hour,
            "dow": ts_train.dt.dayofweek,
        }
    )
    lookup = train_df.groupby(["hour", "dow"])["y"].mean()
    global_mean = float(train_df["y"].mean())

    keys = pd.MultiIndex.from_arrays([ts_target.dt.hour, ts_target.dt.dayofweek])
    return lookup.reindex(keys).fillna(global_mean).to_numpy()


# ─────────────────────────────────────────────────────────────
# Skill score
# ─────────────────────────────────────────────────────────────

def skill_score(model_error: float, baseline_error: float) -> float:
    """
    Fractional improvement of a model over a baseline, on any error metric
    where lower is better:

        skill = 1 - (model_error / baseline_error)

     1.0  perfect
     0.0  exactly as good as the baseline
    <0.0  WORSE than doing nothing

    Report this next to R2. It is the number that survives scrutiny.
    """
    if baseline_error == 0:
        return float("nan")
    return 1.0 - (model_error / baseline_error)


# ─────────────────────────────────────────────────────────────
# Evaluation
# ─────────────────────────────────────────────────────────────

def evaluate_baselines(
    y_test: np.ndarray,
    ts_test: pd.Series,
    y_train: Optional[np.ndarray] = None,
    ts_train: Optional[pd.Series] = None,
) -> Dict[str, Dict[str, float]]:
    """
    Score every naive baseline on the test window.

    Returns {baseline_name: metrics_dict}. Each metrics dict comes from
    ml.utils.metrics.compute_regression_metrics and additionally carries `n_scored`,
    the number of points that had enough history to be scored.
    """
    y_test = np.asarray(y_test, dtype=float)
    results: Dict[str, Dict[str, float]] = {}

    candidates = {
        "persistence": persistence_forecast(y_test, horizon=1),
        "seasonal_naive_168h": seasonal_naive_forecast(y_test, season=SEASON_HOURS),
        "drift": drift_forecast(y_test, horizon=1),
    }

    if y_train is not None and ts_train is not None:
        candidates["historical_mean_hour_dow"] = historical_mean_forecast(
            y_train, ts_train, ts_test
        )

    for name, y_hat in candidates.items():
        mask = ~np.isnan(y_hat)
        n_scored = int(mask.sum())
        if n_scored < 100:
            logger.warning(
                f"Baseline '{name}' has only {n_scored} scorable points "
                "— skipping (test window shorter than the required history)."
            )
            continue
        metrics = compute_regression_metrics(
            y_test[mask], y_hat[mask], model_name=name, dataset_split="test"
        )
        metrics["n_scored"] = n_scored
        results[name] = metrics
        logger.info(
            f"{name:<26} MAE={metrics['mae']:8.2f}  "
            f"RMSE={metrics['rmse']:8.2f}  R2={metrics['r2']:.4f}  "
            f"(n={n_scored:,})"
        )

    return results


def compare_against_baselines(
    model_metrics: Dict[str, float],
    baseline_results: Dict[str, Dict[str, float]],
    primary_baseline: str = "seasonal_naive_168h",
) -> Dict[str, float]:
    """
    Compute skill scores for one model against every baseline.

    `primary_baseline` defaults to seasonal-naive rather than persistence,
    because for hourly urban traffic the weekly cycle is the genuinely hard
    thing to beat — persistence flatters any model at a 1-hour horizon.
    """
    out: Dict[str, float] = {}
    for name, bm in baseline_results.items():
        out[f"skill_vs_{name}_mae"] = skill_score(model_metrics["mae"], bm["mae"])
        out[f"skill_vs_{name}_rmse"] = skill_score(model_metrics["rmse"], bm["rmse"])

    if primary_baseline in baseline_results:
        primary = skill_score(
            model_metrics["mae"], baseline_results[primary_baseline]["mae"]
        )
        out["primary_skill_mae"] = primary
        out["primary_baseline"] = primary_baseline
        out["beats_primary_baseline"] = bool(primary > 0)
    return out


def main() -> None:
    from ml.training.data_loader import NeuroCityDataLoader

    logger.info("Evaluating naive baselines on the test split...")
    loader = NeuroCityDataLoader(scale_features=False)
    _, _, _, y_train, _, y_test, meta = loader.load()

    ts_test = meta["timestamps_test"]

    # The climatology baseline needs the training timestamps, which the loader
    # does not return directly, so read them back from the feature matrix.
    from ml.training.data_loader import FEATURE_FILE

    full = pd.read_parquet(FEATURE_FILE, engine="pyarrow").sort_values("timestamp")
    ts_train = full["timestamp"].iloc[: len(y_train)].reset_index(drop=True)

    results = evaluate_baselines(y_test, ts_test, y_train, ts_train)

    EVALUATION_DIR.mkdir(parents=True, exist_ok=True)
    out_path = EVALUATION_DIR / "baseline_report.json"
    with open(out_path, "w") as f:
        json.dump(
            {
                "target": "traffic_flow_vehicles_per_hour",
                "season_hours": SEASON_HOURS,
                "n_test": int(len(y_test)),
                "baselines": results,
                "note": (
                    "Any learned model MUST be reported alongside these numbers. "
                    "Quote skill score vs seasonal_naive_168h, not R2 alone."
                ),
            },
            f,
            indent=2,
            default=float,
        )
    logger.success(f"Baseline report written to {out_path}")


if __name__ == "__main__":
    main()
