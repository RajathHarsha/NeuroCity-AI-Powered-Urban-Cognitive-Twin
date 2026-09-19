"""
NeuroCity — Prediction Ledger
==============================

What this is
------------
Every forecast the City Brain makes is written down with the time it is
supposed to come true. When that moment passes, the ledger looks up what
actually happened and records the error.

Why it matters
--------------
The project's headline claim was an offline test-set score: "R2 = 0.9864".
Offline scores describe a frozen sample of a US freeway in 2012-2018. They say
nothing about whether the system is right about Bengaluru this afternoon.

The ledger answers the question an operator actually has -- "how wrong is this
thing, lately?" -- and it answers it continuously, in production, including
when the answer is unflattering. Live accuracy will be substantially worse
than the offline number. That is the correct and expected result of comparing
a model against reality instead of against its own test split, and publishing
it is the point.

It also gives the system three things it could not have before:
  * drift detection, by watching live error rise over time;
  * a retraining trigger grounded in observed error, not a calendar;
  * a skill score against the naive baselines, computed on live data.

Storage
-------
Uses the Mongo `Prediction` document when Mongo is available -- that model
already carries `actual_value`, `absolute_error` and a 30-day TTL index, and
was previously written by nothing.

When Mongo is unavailable the ledger degrades to a bounded in-memory ring
buffer so the feature still demonstrates, and `storage` in the API response
says which backend is live. It never silently pretends to have history it
does not have.
"""

from __future__ import annotations

import statistics
from collections import deque
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any, Deque, Dict, List, Optional

from loguru import logger

# Bounded so the fallback cannot grow without limit in a long-running process.
MAX_MEMORY_ENTRIES = 5_000

# A prediction is scored once this much time has passed beyond its target.
SCORING_GRACE = timedelta(minutes=2)


@dataclass
class LedgerEntry:
    """One forecast and, eventually, what actually happened."""

    prediction_id: str
    corridor_id: str
    corridor_name: str
    metric: str                      # "congestion" | "flow"
    horizon_minutes: int
    predicted_at: datetime
    target_at: datetime
    predicted_value: float
    engine: str                      # model name, or "heuristic"
    # Naive baselines computed at prediction time, so the skill score is
    # honest: the baseline never gets to see the future either.
    baseline_persistence: Optional[float] = None
    baseline_seasonal: Optional[float] = None

    actual_value: Optional[float] = None
    absolute_error: Optional[float] = None
    scored_at: Optional[datetime] = None
    extra: Dict[str, Any] = field(default_factory=dict)

    @property
    def is_scored(self) -> bool:
        return self.actual_value is not None

    def score(self, actual: float) -> None:
        self.actual_value = actual
        self.absolute_error = abs(self.predicted_value - actual)
        self.scored_at = datetime.now(timezone.utc)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "prediction_id": self.prediction_id,
            "corridor_id": self.corridor_id,
            "corridor_name": self.corridor_name,
            "metric": self.metric,
            "horizon_minutes": self.horizon_minutes,
            "predicted_at": self.predicted_at.isoformat(),
            "target_at": self.target_at.isoformat(),
            "predicted_value": round(self.predicted_value, 4),
            "engine": self.engine,
            "baseline_persistence": self.baseline_persistence,
            "baseline_seasonal": self.baseline_seasonal,
            "actual_value": (
                round(self.actual_value, 4) if self.actual_value is not None else None
            ),
            "absolute_error": (
                round(self.absolute_error, 4)
                if self.absolute_error is not None
                else None
            ),
            "scored_at": self.scored_at.isoformat() if self.scored_at else None,
            "status": "scored" if self.is_scored else "pending",
        }


class PredictionLedger:
    """Append-only record of forecasts and their realised error."""

    def __init__(self) -> None:
        self._entries: Deque[LedgerEntry] = deque(maxlen=MAX_MEMORY_ENTRIES)
        self._mongo_available: Optional[bool] = None

    # ── storage backend ──────────────────────────────────────

    async def _mongo(self):
        """Return the Prediction document class, or None when Mongo is down."""
        if self._mongo_available is False:
            return None
        try:
            from app.models.mongo.prediction import Prediction

            # Cheap liveness probe; Beanie raises if init_beanie never ran.
            await Prediction.find_one({})
            self._mongo_available = True
            return Prediction
        except Exception as e:  # noqa: BLE001
            if self._mongo_available is not False:
                logger.warning(
                    f"Prediction ledger falling back to in-memory storage: {e}"
                )
            self._mongo_available = False
            return None

    @property
    def storage(self) -> str:
        if self._mongo_available is True:
            return "mongodb"
        if self._mongo_available is False:
            return "memory"
        return "unknown"

    # ── recording ────────────────────────────────────────────

    async def record(
        self,
        *,
        corridor_id: str,
        corridor_name: str,
        metric: str,
        horizon_minutes: int,
        predicted_value: float,
        engine: str,
        baseline_persistence: Optional[float] = None,
        baseline_seasonal: Optional[float] = None,
        extra: Optional[Dict[str, Any]] = None,
    ) -> LedgerEntry:
        """Write a forecast down before it can be checked against reality."""
        import uuid

        now = datetime.now(timezone.utc)
        entry = LedgerEntry(
            prediction_id=str(uuid.uuid4()),
            corridor_id=corridor_id,
            corridor_name=corridor_name,
            metric=metric,
            horizon_minutes=horizon_minutes,
            predicted_at=now,
            target_at=now + timedelta(minutes=horizon_minutes),
            predicted_value=float(predicted_value),
            engine=engine,
            baseline_persistence=baseline_persistence,
            baseline_seasonal=baseline_seasonal,
            extra=extra or {},
        )
        self._entries.append(entry)

        Prediction = await self._mongo()
        if Prediction is not None:
            try:
                await Prediction(
                    prediction_id=entry.prediction_id,
                    zone_id=corridor_id,
                    model_name=engine,
                    model_version="live",
                    prediction_type=metric,
                    horizon_minutes=horizon_minutes,
                    predicted_at=entry.predicted_at,
                    target_datetime=entry.target_at,
                    predicted_value=entry.predicted_value,
                    extra_metadata={
                        "corridor_name": corridor_name,
                        "baseline_persistence": baseline_persistence,
                        "baseline_seasonal": baseline_seasonal,
                        **(extra or {}),
                    },
                ).insert()
            except Exception as e:  # noqa: BLE001
                logger.warning(f"Ledger Mongo write failed: {e}")

        return entry

    async def record_city_state(self, state: Dict[str, Any]) -> int:
        """
        Record one forecast per corridor that the brain says is forming a jam.

        Called on each engine tick. Only corridors with an actual prediction
        are recorded -- writing a row for every corridor every minute would
        bury the signal and inflate the apparent sample size.
        """
        written = 0
        for corridor in state.get("traffic", []):
            pj = corridor.get("predicted_jam")
            if not pj or pj.get("state") != "forming":
                continue
            eta = int(pj.get("eta_minutes", 30))
            await self.record(
                corridor_id=corridor["id"],
                corridor_name=corridor.get("name", corridor["id"]),
                metric="congestion",
                horizon_minutes=eta,
                # The brain asserts congestion crosses 0.8 when a jam forms.
                predicted_value=0.8,
                engine="city_brain_rules",
                # Persistence baseline: assume it stays exactly as it is now.
                baseline_persistence=float(corridor.get("congestion", 0.0)),
                extra={
                    "confidence_claimed": pj.get("confidence"),
                    "congestion_at_prediction": corridor.get("congestion"),
                    "real_incidents_nearby": corridor.get("real_incidents_nearby"),
                },
            )
            written += 1
        return written

    # ── scoring ──────────────────────────────────────────────

    async def score_due(self, observed: Dict[str, float]) -> int:
        """
        Score every matured, unscored prediction against observed values.

        `observed` maps corridor_id -> the value actually measured now.
        """
        now = datetime.now(timezone.utc)
        scored = 0

        for entry in self._entries:
            if entry.is_scored:
                continue
            if now < entry.target_at + SCORING_GRACE:
                continue  # not due yet
            actual = observed.get(entry.corridor_id)
            if actual is None:
                continue
            entry.score(float(actual))
            scored += 1

            Prediction = await self._mongo()
            if Prediction is not None:
                try:
                    doc = await Prediction.find_one(
                        Prediction.prediction_id == entry.prediction_id
                    )
                    if doc is not None:
                        doc.set_actual(float(actual))
                        await doc.save()
                except Exception as e:  # noqa: BLE001
                    logger.warning(f"Ledger Mongo score failed: {e}")

        if scored:
            logger.info(f"Prediction ledger scored {scored} matured forecast(s)")
        return scored

    async def score_from_city_state(self, state: Dict[str, Any]) -> int:
        observed = {
            c["id"]: float(c.get("congestion", 0.0))
            for c in state.get("traffic", [])
        }
        return await self.score_due(observed)

    # ── reporting ────────────────────────────────────────────

    def live_accuracy(self, hours: int = 24) -> Dict[str, Any]:
        """
        Observed accuracy over a recent window.

        Returns explicit nulls, never zeros, when nothing has matured yet:
        an MAE of 0.0 and "no data" must not look the same.
        """
        cutoff = datetime.now(timezone.utc) - timedelta(hours=hours)
        scored = [
            e
            for e in self._entries
            if e.is_scored and e.scored_at and e.scored_at >= cutoff
        ]
        pending = [e for e in self._entries if not e.is_scored]

        if not scored:
            return {
                "window_hours": hours,
                "n_scored": 0,
                "n_pending": len(pending),
                "mae": None,
                "median_absolute_error": None,
                "skill_vs_persistence": None,
                "storage": self.storage,
                "note": (
                    "No predictions have matured in this window yet. The "
                    "ledger reports nothing rather than reporting zero."
                ),
            }

        errors = [e.absolute_error for e in scored if e.absolute_error is not None]
        mae = statistics.fmean(errors)

        # Skill vs the persistence baseline recorded at prediction time.
        paired = [
            (e.absolute_error, abs(e.baseline_persistence - e.actual_value))
            for e in scored
            if e.baseline_persistence is not None
            and e.actual_value is not None
            and e.absolute_error is not None
        ]
        skill = None
        if paired:
            base_mae = statistics.fmean(b for _, b in paired)
            if base_mae > 0:
                skill = 1.0 - (statistics.fmean(m for m, _ in paired) / base_mae)

        by_engine: Dict[str, List[float]] = {}
        for e in scored:
            if e.absolute_error is not None:
                by_engine.setdefault(e.engine, []).append(e.absolute_error)

        return {
            "window_hours": hours,
            "n_scored": len(scored),
            "n_pending": len(pending),
            "mae": round(mae, 4),
            "median_absolute_error": round(statistics.median(errors), 4),
            "p90_absolute_error": round(
                sorted(errors)[int(0.9 * (len(errors) - 1))], 4
            ),
            "skill_vs_persistence": (
                round(skill, 4) if skill is not None else None
            ),
            "beats_persistence": (skill > 0) if skill is not None else None,
            "by_engine": {
                k: {"n": len(v), "mae": round(statistics.fmean(v), 4)}
                for k, v in by_engine.items()
            },
            "storage": self.storage,
            "caveat": (
                "Observed error against live Bengaluru data. This is the "
                "number that describes real performance -- not the offline "
                "test-set R2, which was measured on a US freeway corpus."
            ),
        }

    def recent(self, limit: int = 50) -> List[Dict[str, Any]]:
        items = list(self._entries)[-limit:]
        return [e.to_dict() for e in reversed(items)]

    def error_timeline(self, buckets: int = 24) -> List[Dict[str, Any]]:
        """Hourly MAE, for the accuracy chart."""
        now = datetime.now(timezone.utc)
        out: List[Dict[str, Any]] = []
        for i in range(buckets - 1, -1, -1):
            start = now - timedelta(hours=i + 1)
            end = now - timedelta(hours=i)
            errs = [
                e.absolute_error
                for e in self._entries
                if e.is_scored
                and e.scored_at
                and start <= e.scored_at < end
                and e.absolute_error is not None
            ]
            out.append(
                {
                    "hour_start": start.isoformat(),
                    "label": start.strftime("%H:00"),
                    "n": len(errs),
                    "mae": round(statistics.fmean(errs), 4) if errs else None,
                }
            )
        return out


# Module-level singleton.
prediction_ledger = PredictionLedger()
