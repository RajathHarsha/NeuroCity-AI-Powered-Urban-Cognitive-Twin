"""
NeuroCity — Prediction Service
===============================
The single seam between the serving layer and the ML artifacts.

This replaces two divergent, partly-broken model loaders:

  * `app/api/v1/routers/predictions.py` loaded models with `pickle.load` and
    hardcoded its own 20-name feature list. Training writes artifacts with
    `joblib.dump`, which uses a custom container for numpy arrays, so
    `pickle.load` fails on any tree ensemble. The router also hardcoded
    `test_mae=144.72 / test_r2=0.9864` and returned `is_ready=True`
    unconditionally, so a rule-based heuristic was reported to operators as a
    98.64%-accurate ML model.

  * `ml/inference/predictor.py` was the intended interface and was never
    imported by the backend.

Design rules enforced here
--------------------------
1. NEVER report a metric that was not read from an artifact on disk.
   If no model is loaded, metrics are None and `is_ml_model` is False.
2. The feature order comes from the trained artifact
   (`model.feature_columns`), never from a list copy-pasted into the router.
   A stale copy silently permutes the feature vector and corrupts every
   prediction while still returning HTTP 200.
3. Inference is CPU-bound and synchronous. It runs in a worker thread so it
   does not stall the asyncio event loop for every other request.
4. The heuristic fallback is clearly labelled as a heuristic everywhere it is
   used. Degrading silently is what created the original integrity problem.
"""

from __future__ import annotations

import asyncio
import json
import math
from datetime import datetime
from pathlib import Path
from threading import Lock
from typing import Any, Dict, List, Optional

import numpy as np
from loguru import logger

# backend/app/services/prediction_service.py
#   .parent x1 = services, x2 = app, x3 = backend, x4 = project root
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent.parent
ML_DIR = PROJECT_ROOT / "ml" / "models" / "baseline"
EVAL_DIR = PROJECT_ROOT / "ml" / "evaluation"

PEAK_HOURS = {8, 9, 10, 17, 18, 19, 20}

# City-wide reference mean, computed from the training corpus
# (UCI #492, n=48,204, mean=3,259.8 veh/hr). See ml/data/DATA_CARD.md.
BASELINE_MEAN = 3260


class PredictionService:
    """Loads the best available model once and serves predictions from it."""

    # Preference order when several artifacts exist. Overridden by the
    # comparison report when one is present.
    MODEL_PRIORITY = ("xgboost", "random_forest", "linear_regression")

    def __init__(self) -> None:
        self._model: Any = None
        self._scaler: Any = None
        self._model_name: Optional[str] = None
        self._feature_columns: List[str] = []
        self._metrics: Dict[str, Optional[float]] = {}
        self._baselines: Dict[str, Any] = {}
        self._load_error: Optional[str] = None
        self._loaded = False
        self._lock = Lock()

    # ── loading ──────────────────────────────────────────────

    def _best_model_name(self) -> Optional[str]:
        report = EVAL_DIR / "phase3_comparison_report.json"
        if report.exists():
            try:
                with open(report) as f:
                    return json.load(f).get("best_model_by_mae")
            except Exception as e:  # noqa: BLE001
                logger.warning(f"Could not read comparison report: {e}")
        return None

    def _load(self) -> None:
        """Idempotent, thread-safe, best-effort load. Never raises."""
        if self._loaded:
            return
        with self._lock:
            if self._loaded:
                return
            self._loaded = True

            try:
                import joblib
            except ImportError as e:  # noqa: BLE001
                self._load_error = f"joblib unavailable: {e}"
                logger.error(self._load_error)
                return

            order: List[str] = []
            best = self._best_model_name()
            if best:
                order.append(best)
            order += [m for m in self.MODEL_PRIORITY if m not in order]

            for name in order:
                path = ML_DIR / f"{name}_model.pkl"
                if not path.exists():
                    continue
                try:
                    # joblib.load, NOT pickle.load: training uses joblib.dump,
                    # whose numpy container pickle cannot read back.
                    obj = joblib.load(path)
                except Exception as e:  # noqa: BLE001
                    logger.warning(f"Failed to load {path.name}: {e}")
                    continue

                self._model = obj
                self._model_name = name

                cols = getattr(obj, "feature_columns", None)
                if not cols:
                    logger.error(
                        f"Artifact {path.name} has no `feature_columns`. "
                        "Refusing to use it: without the training feature order "
                        "the input vector cannot be built safely."
                    )
                    self._model = None
                    self._model_name = None
                    self._load_error = f"{path.name} is missing feature_columns"
                    continue

                self._feature_columns = list(cols)
                logger.success(
                    f"Prediction service loaded '{name}' "
                    f"({len(self._feature_columns)} features)"
                )
                break
            else:
                self._load_error = (
                    "No trained model found. Run `make ml-train`. "
                    "Serving rule-based heuristic predictions until then."
                )
                logger.warning(self._load_error)

            scaler_path = ML_DIR / "feature_scaler.pkl"
            if self._model is not None and scaler_path.exists():
                try:
                    self._scaler = joblib.load(scaler_path)
                except Exception as e:  # noqa: BLE001
                    logger.warning(f"Scaler load failed: {e}")

            self._metrics = self._read_metrics()
            self._baselines = self._read_baselines()

    def _read_metrics(self) -> Dict[str, Optional[float]]:
        """Read test metrics from disk. Returns Nones when unavailable."""
        empty: Dict[str, Optional[float]] = {
            "test_mae": None,
            "test_rmse": None,
            "test_r2": None,
            "test_smape": None,
        }
        if not self._model_name:
            return empty

        path = ML_DIR / f"{self._model_name}_metrics.json"
        if not path.exists():
            return empty
        try:
            with open(path) as f:
                test = json.load(f).get("test", {})
        except Exception as e:  # noqa: BLE001
            logger.warning(f"Could not read {path.name}: {e}")
            return empty

        def num(key: str) -> Optional[float]:
            v = test.get(key)
            return float(v) if isinstance(v, (int, float)) else None

        return {
            "test_mae": num("mae"),
            "test_rmse": num("rmse"),
            "test_r2": num("r2"),
            "test_smape": num("smape"),
        }

    def _read_baselines(self) -> Dict[str, Any]:
        """Naive-baseline scores, so callers can compute a skill score."""
        path = EVAL_DIR / "baseline_report.json"
        if not path.exists():
            return {}
        try:
            with open(path) as f:
                return json.load(f).get("baselines", {})
        except Exception as e:  # noqa: BLE001
            logger.warning(f"Could not read baseline report: {e}")
            return {}

    # ── introspection ────────────────────────────────────────

    @property
    def is_ml_model(self) -> bool:
        self._load()
        return self._model is not None

    @property
    def active_engine(self) -> str:
        self._load()
        return self._model_name if self._model is not None else "heuristic"

    def model_info(self) -> Dict[str, Any]:
        """
        Honest description of what is actually serving predictions.

        Every metric is either read from an artifact or None. There are no
        fallback constants: a heuristic must never be able to report an R2.
        """
        self._load()
        is_ml = self._model is not None

        skill: Optional[float] = None
        primary = self._baselines.get("seasonal_naive_168h") or self._baselines.get(
            "persistence"
        )
        mae = self._metrics.get("test_mae")
        if is_ml and primary and mae and primary.get("mae"):
            skill = 1.0 - (mae / float(primary["mae"]))

        return {
            "model_name": self.active_engine,
            "active_engine": self.active_engine,
            "using_ml_model": is_ml,
            # `is_ready` now means "a trained model is loaded", not
            # "the endpoint will return 200".
            "is_ready": is_ml,
            "heuristic_available": True,
            "load_error": self._load_error,
            "feature_count": len(self._feature_columns),
            "feature_columns": list(self._feature_columns),
            "test_mae": self._metrics.get("test_mae"),
            "test_rmse": self._metrics.get("test_rmse"),
            "test_r2": self._metrics.get("test_r2"),
            "test_smape": self._metrics.get("test_smape"),
            "baselines": self._baselines,
            "skill_vs_seasonal_naive_mae": skill,
            "metrics_source": (
                f"ml/models/baseline/{self._model_name}_metrics.json"
                if is_ml and any(v is not None for v in self._metrics.values())
                else None
            ),
            "training_corpus": {
                "dataset": "UCI #492 Metro Interstate Traffic Volume",
                "location": "Westbound I-94, Minneapolis-St Paul, MN, USA",
                "period": "2012-10-02 to 2018-09-30",
                "n_rows": 48204,
                "is_local_to_serving_city": False,
                "caveat": (
                    "Offline metrics are measured on a US freeway corpus. They "
                    "do not describe live accuracy in Bengaluru. See the "
                    "prediction ledger for live, observed accuracy."
                ),
            },
        }

    # ── feature construction ─────────────────────────────────

    def build_features(
        self,
        hour: int,
        day_of_week: int,
        current_flow: Optional[float],
        weather: Optional[str],
        month: Optional[int] = None,
        is_holiday: bool = False,
    ) -> Dict[str, float]:
        """
        Build a named feature dict from simple, operator-supplied inputs.

        Only features the trained model actually declares are emitted. The
        previous implementation hardcoded `speed_lag_1h=30.0` and
        `occupancy_lag_1h=0.5` — constants for the model's two highest-weighted
        inputs — and set every flow lag to the same value, which flattened the
        model into a near-constant function.

        Lags we genuinely do not know are left absent rather than invented;
        `vectorize` records which ones were missing so confidence can reflect it.
        """
        month = month or datetime.now().month
        w = (weather or "clear").lower()
        rainy = w in ("rain", "drizzle", "storm", "thunderstorm")

        feats: Dict[str, float] = {
            "hour_sin": math.sin(2 * math.pi * hour / 24),
            "hour_cos": math.cos(2 * math.pi * hour / 24),
            "dow_sin": math.sin(2 * math.pi * day_of_week / 7),
            "dow_cos": math.cos(2 * math.pi * day_of_week / 7),
            "month_sin": math.sin(2 * math.pi * month / 12),
            "month_cos": math.cos(2 * math.pi * month / 12),
            "is_weekend": 1.0 if day_of_week >= 5 else 0.0,
            "is_rush_hour": 1.0 if hour in PEAK_HOURS else 0.0,
            "is_holiday": 1.0 if is_holiday else 0.0,
            "holiday": 1.0 if is_holiday else 0.0,
            "temperature": 25.0,
            "rain_1h": 2.0 if rainy else 0.0,
            "snow_1h": 0.0,
            "clouds_all": 80.0 if rainy or w in ("clouds", "cloudy", "fog") else 20.0,
            "weather_encoded": float(
                {"clear": 0, "clouds": 1, "mist": 2, "fog": 3, "haze": 4,
                 "rain": 5, "drizzle": 6, "snow": 7, "thunderstorm": 8}.get(w, 0)
            ),
        }

        if current_flow is not None:
            # Only flow_lag_1h is genuinely known from a single observation.
            feats["flow_lag_1h"] = float(current_flow)

        return feats

    def vectorize(self, features: Dict[str, float]) -> tuple[np.ndarray, List[str]]:
        """Order a feature dict into the model's training column order."""
        self._load()
        missing: List[str] = []
        row: List[float] = []
        for col in self._feature_columns:
            v = features.get(col)
            if v is None:
                missing.append(col)
                row.append(0.0)
            else:
                row.append(float(v))
        return np.array(row, dtype=np.float64).reshape(1, -1), missing

    # ── inference ────────────────────────────────────────────

    def _predict_sync(self, X: np.ndarray) -> float:
        if self._scaler is not None:
            try:
                X = self._scaler.transform(X)
            except Exception as e:  # noqa: BLE001
                logger.warning(f"Scaler transform failed, using raw features: {e}")
        return float(np.clip(self._model.predict(X), 0, None)[0])

    async def predict(
        self,
        features: Dict[str, float],
        hour: int,
        day_of_week: int,
        current_flow: Optional[float] = None,
        weather: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Predict flow. Always returns a result; `engine` states which path ran.
        """
        self._load()

        if self._model is not None:
            X, missing = self.vectorize(features)
            try:
                # Off the event loop: sklearn/xgboost predict is blocking C code.
                value = await asyncio.to_thread(self._predict_sync, X)
                coverage = 1.0 - (len(missing) / max(1, len(self._feature_columns)))
                return {
                    "predicted_flow": round(value, 2),
                    "engine": self._model_name,
                    "is_ml_model": True,
                    "feature_coverage": round(coverage, 3),
                    "missing_features": missing,
                    "confidence": (
                        "high" if coverage >= 0.95
                        else "medium" if coverage >= 0.7
                        else "low"
                    ),
                    "confidence_basis": (
                        "Feature coverage only. This is NOT a calibrated "
                        "probability. See the prediction ledger for observed "
                        "live error."
                    ),
                }
            except Exception as e:  # noqa: BLE001
                logger.error(f"ML inference failed, falling back to heuristic: {e}")

        value = self.heuristic_flow(hour, day_of_week, current_flow, weather)
        return {
            "predicted_flow": float(value),
            "engine": "heuristic",
            "is_ml_model": False,
            "feature_coverage": None,
            "missing_features": [],
            "confidence": "low",
            "confidence_basis": (
                "Rule-based time-of-day and weather curve. No trained model is "
                "loaded, so this carries no learned accuracy guarantee."
            ),
        }

    # ── heuristic fallback ───────────────────────────────────

    @staticmethod
    def heuristic_flow(
        hour: int,
        day_of_week: int,
        current_flow: Optional[float] = None,
        weather: Optional[str] = None,
    ) -> int:
        """
        Deterministic rule-based flow estimate. Always available.

        This is explicitly a fallback, not a model. It is labelled as such in
        every response that uses it.
        """
        is_weekend = day_of_week in (5, 6)

        if hour in PEAK_HOURS:
            mult = 1.6
        elif hour >= 22 or hour < 6:
            mult = 0.4
        else:
            mult = 1.05
        if is_weekend:
            mult = 1 + (mult - 1) * 0.6

        weather_factor = {
            "clear": 1.0, "clouds": 0.98, "cloudy": 0.98, "fog": 0.9,
            "rain": 0.85, "drizzle": 0.9, "storm": 0.7,
            "thunderstorm": 0.7, "snow": 0.75,
        }.get((weather or "clear").lower(), 1.0)

        base = float(current_flow) if current_flow else BASELINE_MEAN
        # Shrink toward the corpus mean so a single noisy observation cannot
        # send the forecast to an implausible value.
        base = 0.5 * base + 0.5 * BASELINE_MEAN
        return max(50, round(base * mult * weather_factor))

    @staticmethod
    def congestion_level(hour: int, day_of_week: int, weather: Optional[str]) -> str:
        night = hour >= 22 or hour < 6
        peak = hour in PEAK_HOURS
        bad = (weather or "").lower() in (
            "rain", "fog", "storm", "thunderstorm", "snow", "drizzle"
        )
        if night:
            return "low"
        if peak:
            return "severe" if bad else "high"
        return "high" if bad else "moderate"


# Module-level singleton. Safe: the service is read-only after load.
prediction_service = PredictionService()
