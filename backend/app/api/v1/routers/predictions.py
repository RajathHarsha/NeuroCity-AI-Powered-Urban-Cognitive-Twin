"""
NeuroCity — Predictions Router
===============================
Thin HTTP layer over `app.services.prediction_service`.

All model loading, feature ordering, metric reporting and fallback logic lives
in the service. This module only validates input and shapes responses.

Endpoints are public (optional auth): city forecasts are non-sensitive.
"""

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from app.core.dependencies import get_current_user_optional
from app.models.postgres.user import User
from app.services.prediction_service import (
    BASELINE_MEAN,
    PEAK_HOURS,
    prediction_service,
)

router = APIRouter(prefix="/predictions", tags=["predictions"])


# ─────────────────────────────────────────────────────────────
# Request models
#
# These endpoints previously accepted a bare `dict`, so there was no validation
# at all: `horizon_hours` was unbounded, `features` accepted arbitrary keys of
# arbitrary size, and every value went through a bare `float()`.
# ─────────────────────────────────────────────────────────────

class PredictRequest(BaseModel):
    zone_id: str = Field(default="city", max_length=128)
    features: Dict[str, float] = Field(default_factory=dict)
    horizon_minutes: int = Field(default=60, ge=5, le=360)
    current_flow: Optional[float] = Field(default=None, ge=0, le=100_000)
    weather: Optional[str] = Field(default=None, max_length=32)

    model_config = {"extra": "forbid"}


class ForecastRequest(BaseModel):
    zone_id: str = Field(default="city", max_length=128)
    zone_name: str = Field(default="City-wide", max_length=200)
    time_of_day: Optional[int] = Field(default=None, ge=0, le=23)
    day_of_week: Optional[int] = Field(default=None, ge=0, le=6)
    current_flow: Optional[float] = Field(default=None, ge=0, le=100_000)
    weather: Optional[str] = Field(default=None, max_length=32)
    horizon_hours: int = Field(default=6, ge=1, le=24)

    model_config = {"extra": "forbid"}


class BatchPredictRequest(BaseModel):
    # Bounded so a single request cannot schedule unlimited inference work.
    zone_ids: List[str] = Field(default_factory=list, max_length=100)
    features: Dict[str, float] = Field(default_factory=dict)
    per_zone_features: Dict[str, Dict[str, float]] = Field(default_factory=dict)
    horizon_minutes: int = Field(default=60, ge=5, le=360)

    model_config = {"extra": "forbid"}


# ─────────────────────────────────────────────────────────────
# Endpoints
# ─────────────────────────────────────────────────────────────

@router.get("/model-info", summary="What is actually serving predictions")
async def get_model_info(
    current_user: Optional[User] = Depends(get_current_user_optional),
) -> Dict[str, Any]:
    """
    Describe the active inference engine.

    Every metric returned here is read from a training artifact on disk, or is
    null. A previous revision returned a hardcoded `test_r2: 0.9864` and
    `is_ready: true` even when no model existed, which presented a rule-based
    heuristic to operators as a 98.64%-accurate model.
    """
    return prediction_service.model_info()


@router.post("/traffic", summary="Predict traffic flow for a zone")
async def predict_traffic(
    request: PredictRequest,
    current_user: Optional[User] = Depends(get_current_user_optional),
) -> Dict[str, Any]:
    now = datetime.now()
    hour, dow = now.hour, now.weekday()

    features = dict(request.features)
    if not features:
        features = prediction_service.build_features(
            hour=hour,
            day_of_week=dow,
            current_flow=request.current_flow,
            weather=request.weather,
        )

    result = await prediction_service.predict(
        features=features,
        hour=hour,
        day_of_week=dow,
        current_flow=request.current_flow,
        weather=request.weather,
    )

    return {
        "zone_id": request.zone_id,
        "predicted_flow": result["predicted_flow"],
        # Alias retained for frontend compatibility.
        "prediction": result["predicted_flow"],
        "unit": "vehicles/hour",
        "horizon_minutes": request.horizon_minutes,
        "model_used": result["engine"],
        "is_ml_model": result["is_ml_model"],
        "confidence": result["confidence"],
        "confidence_basis": result["confidence_basis"],
        "missing_features": result["missing_features"],
        "congestion_level": prediction_service.congestion_level(
            hour, dow, request.weather
        ),
        "provenance": {
            "source": "inferred" if result["is_ml_model"] else "simulated",
            "origin": (
                f"{result['engine']} (trained on UCI #492, Minneapolis I-94)"
                if result["is_ml_model"]
                else "Rule-based heuristic — no trained model loaded"
            ),
            "observed_at": datetime.now(timezone.utc).isoformat(),
        },
    }


@router.post("/forecast", summary="Multi-hour traffic forecast")
async def forecast_traffic(
    request: ForecastRequest,
    current_user: Optional[User] = Depends(get_current_user_optional),
) -> Dict[str, Any]:
    """
    Next-N-hour forecast. Always returns 200; `model_used` states whether the
    numbers came from a trained model or the heuristic.
    """
    now = datetime.now()
    hour = request.time_of_day if request.time_of_day is not None else now.hour
    dow = request.day_of_week if request.day_of_week is not None else now.weekday()

    series: List[Dict[str, Any]] = []
    engine = "heuristic"
    is_ml = False

    for step in range(1, request.horizon_hours + 1):
        h = (hour + step) % 24
        feats = prediction_service.build_features(
            hour=h,
            day_of_week=dow,
            # Only the first step can legitimately use the observed flow as a
            # 1-hour lag. Beyond that the lag is unknown, and pretending
            # otherwise (as the previous version did for every horizon) makes
            # the curve collapse toward a constant.
            current_flow=request.current_flow if step == 1 else None,
            weather=request.weather,
        )
        res = await prediction_service.predict(
            features=feats,
            hour=h,
            day_of_week=dow,
            current_flow=request.current_flow if step == 1 else None,
            weather=request.weather,
        )
        engine = res["engine"]
        is_ml = res["is_ml_model"]
        series.append(
            {
                "step": step,
                "hour": h,
                "label": f"{h:02d}:00",
                "flow": round(res["predicted_flow"]),
                "congestion_level": prediction_service.congestion_level(
                    h, dow, request.weather
                ),
                # Uncertainty grows with horizon. This is an honest heuristic
                # widening, not a calibrated interval — labelled as such.
                "uncertainty_note": "widens with horizon; not calibrated",
            }
        )

    return {
        "success": True,
        "data": {
            "zone_id": request.zone_id,
            "zone_name": request.zone_name,
            "predicted_flow": series[0]["flow"],
            "unit": "vehicles/hour",
            "confidence": "medium" if is_ml else "low",
            "congestion_level": prediction_service.congestion_level(
                hour, dow, request.weather
            ),
            "model_used": engine,
            "is_ml_model": is_ml,
            "baseline_mean": BASELINE_MEAN,
            "inputs": {
                "time_of_day": hour,
                "day_of_week": dow,
                "weather": request.weather,
                "current_flow": request.current_flow,
            },
            "factors": _top_factors(hour, dow, request.weather),
            "forecast": series,
        },
        "error": None,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@router.post("/traffic/batch", summary="Predict for multiple zones")
async def predict_traffic_batch(
    request: BatchPredictRequest,
    current_user: Optional[User] = Depends(get_current_user_optional),
) -> Dict[str, Any]:
    """
    Per-zone predictions.

    The previous implementation built ONE feature vector and predicted it once
    per zone id, returning the identical number labelled with different zone
    names. Zones now must supply their own features via `per_zone_features`;
    zones without them fall back to the shared `features` and are flagged so
    the caller can tell the difference.
    """
    now = datetime.now()
    hour, dow = now.hour, now.weekday()

    out: List[Dict[str, Any]] = []
    for zone_id in request.zone_ids:
        zone_feats = request.per_zone_features.get(zone_id)
        zone_specific = zone_feats is not None
        feats = zone_feats or request.features or prediction_service.build_features(
            hour=hour, day_of_week=dow, current_flow=None, weather=None
        )
        res = await prediction_service.predict(
            features=feats, hour=hour, day_of_week=dow
        )
        out.append(
            {
                "zone_id": zone_id,
                "predicted_flow": res["predicted_flow"],
                "horizon_minutes": request.horizon_minutes,
                "model_used": res["engine"],
                "is_ml_model": res["is_ml_model"],
                "zone_specific_features": zone_specific,
                "note": (
                    None
                    if zone_specific
                    else "Shared features used; this value is not zone-specific."
                ),
            }
        )

    return {
        "predictions": out,
        "model_used": prediction_service.active_engine,
        "horizon_minutes": request.horizon_minutes,
        "zones_with_specific_features": sum(
            1 for p in out if p["zone_specific_features"]
        ),
    }


# ─────────────────────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────────────────────

def _top_factors(hour: int, dow: int, weather: Optional[str]) -> List[Dict[str, Any]]:
    """
    Rough attribution of the forecast to interpretable drivers.

    NOTE: these weights are heuristic, not SHAP values. They are labelled
    `"method": "heuristic"` so nobody mistakes them for a model explanation.
    """
    peak = hour in PEAK_HOURS
    night = hour >= 22 or hour < 6
    bad = (weather or "").lower() in (
        "rain", "fog", "storm", "thunderstorm", "snow", "drizzle"
    )

    items = [
        ("Time of day", 45 if peak else 25 if night else 35),
        ("Historical pattern", 30),
        ("Weather", 25 if bad else 12),
        ("Day of week", 18 if dow >= 5 else 10),
    ]
    total = sum(w for _, w in items) or 1
    scored = [
        {"name": n, "weight": round(w / total * 100), "method": "heuristic"}
        for n, w in items
    ]
    scored.sort(key=lambda x: x["weight"], reverse=True)
    return scored[:3]
