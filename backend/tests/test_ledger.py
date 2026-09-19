"""
Tests for the prediction ledger.

The property that matters most: the ledger must never report a flattering
number it cannot support. "No data" and "zero error" must be distinguishable.
"""

from datetime import datetime, timedelta, timezone

import pytest

from app.services.ledger_service import LedgerEntry, PredictionLedger


@pytest.fixture
def ledger():
    led = PredictionLedger()
    # Skip the Mongo probe: these tests exercise the in-memory path.
    led._mongo_available = False
    return led


def _entry(**kw) -> LedgerEntry:
    now = datetime.now(timezone.utc)
    defaults = dict(
        prediction_id="p1",
        corridor_id="silk_board",
        corridor_name="Silk Board",
        metric="congestion",
        horizon_minutes=15,
        predicted_at=now - timedelta(minutes=20),
        target_at=now - timedelta(minutes=5),
        predicted_value=0.8,
        engine="city_brain_rules",
    )
    defaults.update(kw)
    return LedgerEntry(**defaults)


# ─────────────────────────────────────────────────────────────
# Empty-state honesty
# ─────────────────────────────────────────────────────────────

def test_empty_ledger_reports_null_not_zero(ledger):
    report = ledger.live_accuracy()
    assert report["n_scored"] == 0
    assert report["mae"] is None, "an empty ledger must not report MAE 0.0"
    assert report["skill_vs_persistence"] is None
    assert "reports nothing rather than reporting zero" in report["note"]


def test_timeline_buckets_are_null_when_empty(ledger):
    buckets = ledger.error_timeline(buckets=3)
    assert len(buckets) == 3
    assert all(b["mae"] is None and b["n"] == 0 for b in buckets)


# ─────────────────────────────────────────────────────────────
# Recording and scoring
# ─────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_record_creates_pending_entry(ledger):
    entry = await ledger.record(
        corridor_id="hebbal",
        corridor_name="Hebbal",
        metric="congestion",
        horizon_minutes=30,
        predicted_value=0.75,
        engine="city_brain_rules",
    )
    assert not entry.is_scored
    assert entry.target_at > entry.predicted_at
    assert ledger.recent()[0]["status"] == "pending"


@pytest.mark.asyncio
async def test_immature_predictions_are_not_scored(ledger):
    await ledger.record(
        corridor_id="hebbal",
        corridor_name="Hebbal",
        metric="congestion",
        horizon_minutes=30,     # not due for 30 minutes
        predicted_value=0.75,
        engine="rules",
    )
    scored = await ledger.score_due({"hebbal": 0.9})
    assert scored == 0


@pytest.mark.asyncio
async def test_matured_prediction_is_scored(ledger):
    ledger._entries.append(_entry(predicted_value=0.8))
    scored = await ledger.score_due({"silk_board": 0.6})
    assert scored == 1
    entry = ledger._entries[0]
    assert entry.is_scored
    assert entry.actual_value == 0.6
    assert entry.absolute_error == pytest.approx(0.2)


@pytest.mark.asyncio
async def test_scoring_is_idempotent(ledger):
    ledger._entries.append(_entry())
    assert await ledger.score_due({"silk_board": 0.6}) == 1
    assert await ledger.score_due({"silk_board": 0.6}) == 0


@pytest.mark.asyncio
async def test_missing_observation_leaves_entry_pending(ledger):
    ledger._entries.append(_entry())
    scored = await ledger.score_due({"some_other_corridor": 0.5})
    assert scored == 0
    assert not ledger._entries[0].is_scored


# ─────────────────────────────────────────────────────────────
# Reporting
# ─────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_live_accuracy_computes_mae(ledger):
    for pid, pred, actual in [("a", 0.8, 0.6), ("b", 0.8, 0.9), ("c", 0.8, 0.8)]:
        ledger._entries.append(_entry(prediction_id=pid, predicted_value=pred))
    # Score each against its own observation.
    for pid, actual in [("a", 0.6), ("b", 0.9), ("c", 0.8)]:
        e = next(x for x in ledger._entries if x.prediction_id == pid)
        e.score(actual)

    report = ledger.live_accuracy()
    assert report["n_scored"] == 3
    # errors: 0.2, 0.1, 0.0 -> mean 0.1
    assert report["mae"] == pytest.approx(0.1, abs=1e-6)


@pytest.mark.asyncio
async def test_skill_score_detects_a_worse_than_naive_model(ledger):
    """
    A model that is worse than persistence must produce a NEGATIVE skill
    score. This is the check that stops a bad model looking acceptable.
    """
    e = _entry(predicted_value=0.2, baseline_persistence=0.75)
    e.score(0.8)  # model error 0.6, persistence error 0.05
    ledger._entries.append(e)

    report = ledger.live_accuracy()
    assert report["skill_vs_persistence"] < 0
    assert report["beats_persistence"] is False


@pytest.mark.asyncio
async def test_skill_score_positive_when_model_wins(ledger):
    e = _entry(predicted_value=0.79, baseline_persistence=0.4)
    e.score(0.8)  # model error 0.01, persistence error 0.4
    ledger._entries.append(e)

    report = ledger.live_accuracy()
    assert report["skill_vs_persistence"] > 0
    assert report["beats_persistence"] is True


def test_live_accuracy_carries_the_domain_caveat(ledger):
    e = _entry()
    e.score(0.8)
    ledger._entries.append(e)
    report = ledger.live_accuracy()
    assert "US freeway" in report["caveat"]


# ─────────────────────────────────────────────────────────────
# CityState integration
# ─────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_record_city_state_only_logs_forming_jams(ledger):
    state = {
        "traffic": [
            {
                "id": "a", "name": "A", "congestion": 0.5,
                "predicted_jam": {"state": "forming", "eta_minutes": 20,
                                  "confidence": 88},
            },
            {
                "id": "b", "name": "B", "congestion": 0.9,
                "predicted_jam": {"state": "jam_now", "eta_minutes": 0,
                                  "confidence": 95},
            },
            {"id": "c", "name": "C", "congestion": 0.2, "predicted_jam": None},
        ]
    }
    written = await ledger.record_city_state(state)
    assert written == 1, "only 'forming' predictions are falsifiable forecasts"
    assert ledger._entries[0].corridor_id == "a"
    assert ledger._entries[0].baseline_persistence == 0.5


@pytest.mark.asyncio
async def test_memory_buffer_is_bounded(ledger):
    from app.services.ledger_service import MAX_MEMORY_ENTRIES

    for i in range(MAX_MEMORY_ENTRIES + 50):
        ledger._entries.append(_entry(prediction_id=f"p{i}"))
    assert len(ledger._entries) == MAX_MEMORY_ENTRIES


def test_storage_backend_is_disclosed(ledger):
    assert ledger.storage == "memory"
    assert ledger.live_accuracy()["storage"] == "memory"
