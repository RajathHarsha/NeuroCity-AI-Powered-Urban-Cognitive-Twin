"""
NeuroCity — Prediction Ledger Router
=====================================
Live, observed accuracy — as opposed to the offline test-set score.

The distinction matters and is stated in every response. The offline R2 was
measured on UCI #492 (a US freeway, 2012-2018). These endpoints report how
wrong the system has actually been about Bengaluru, recently, including when
that is unflattering.
"""

from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, Query

from app.core.dependencies import get_current_user_optional
from app.models.postgres.user import User
from app.services.ledger_service import prediction_ledger
from app.services.prediction_service import prediction_service

router = APIRouter(prefix="/ledger", tags=["prediction-ledger"])


@router.get("/live-accuracy", summary="Observed accuracy over a recent window")
async def live_accuracy(
    hours: int = Query(24, ge=1, le=720),
    current_user: Optional[User] = Depends(get_current_user_optional),
) -> Dict[str, Any]:
    """
    How wrong have we been, lately?

    Returns nulls (not zeros) when nothing has matured yet: "no data" and
    "perfect accuracy" must never look the same.
    """
    live = prediction_ledger.live_accuracy(hours=hours)
    offline = prediction_service.model_info()

    return {
        "live": live,
        "offline_reference": {
            "test_mae": offline["test_mae"],
            "test_r2": offline["test_r2"],
            "engine": offline["active_engine"],
            "corpus": offline["training_corpus"],
        },
        "why_these_differ": (
            "The offline figures describe a frozen hold-out split of a US "
            "freeway dataset. The live figures describe this deployment "
            "against Bengaluru today. Expect the live numbers to be worse; "
            "that gap is the honest measure of domain shift, and it is the "
            "number to quote."
        ),
    }


@router.get("/timeline", summary="Hourly error timeline")
async def timeline(
    buckets: int = Query(24, ge=1, le=168),
    current_user: Optional[User] = Depends(get_current_user_optional),
) -> Dict[str, Any]:
    """Mean absolute error per hour. `mae` is null for empty buckets."""
    return {
        "buckets": prediction_ledger.error_timeline(buckets=buckets),
        "storage": prediction_ledger.storage,
    }


@router.get("/recent", summary="Most recent ledger entries")
async def recent(
    limit: int = Query(50, ge=1, le=500),
    current_user: Optional[User] = Depends(get_current_user_optional),
) -> Dict[str, Any]:
    """
    Individual forecasts with their outcome, newest first.

    Entries with `status: "pending"` have not reached their target time yet.
    """
    entries = prediction_ledger.recent(limit=limit)
    return {
        "entries": entries,
        "count": len(entries),
        "storage": prediction_ledger.storage,
    }
