"""
Tests for the counterfactual ("Ghost City") engine.

The key property: the engine must never present the ASSUMED intervention
effect as a MEASURED one, and must refuse to produce an effect estimate until
it has enough completed trials.
"""

from datetime import datetime, timedelta, timezone

import pytest

from app.brain.counterfactual import CounterfactualEngine, InterventionTrial


@pytest.fixture
def engine():
    return CounterfactualEngine()


def _open(engine, corridor_id="silk_board", **kw):
    params = dict(
        corridor_id=corridor_id,
        corridor_name="Silk Board",
        action="signal_retime",
        congestion_before=0.85,
        assumed_relief=0.12,
        ttl_minutes=30,
        capacity=6000,
    )
    params.update(kw)
    return engine.open_trial(**params)


# ─────────────────────────────────────────────────────────────
# Trial lifecycle
# ─────────────────────────────────────────────────────────────

def test_open_trial_registers_it(engine):
    trial = _open(engine)
    assert trial.is_active
    assert engine.get("silk_board") is trial
    assert len(engine.active_trials()) == 1


def test_observe_appends_to_both_branches(engine):
    _open(engine)
    now = datetime.now(timezone.utc)
    engine.observe(
        "silk_board",
        at=now,
        actual_congestion=0.73,
        actual_speed=20.0,
        ghost_congestion=0.85,
        ghost_speed=14.0,
    )
    trial = engine.get("silk_board")
    assert len(trial.actual.samples) == 1
    assert len(trial.ghost.samples) == 1


def test_observe_on_unknown_corridor_is_a_noop(engine):
    engine.observe(
        "nonexistent",
        at=datetime.now(timezone.utc),
        actual_congestion=0.5,
        actual_speed=30.0,
        ghost_congestion=0.5,
        ghost_speed=30.0,
    )
    assert engine.active_trials() == []


def test_expired_trials_are_retired(engine):
    trial = _open(engine, ttl_minutes=30)
    trial.expires_at = datetime.now(timezone.utc) - timedelta(minutes=1)
    assert engine.retire_expired() == 1
    assert engine.get("silk_board") is None


# ─────────────────────────────────────────────────────────────
# Impact reporting
# ─────────────────────────────────────────────────────────────

def test_impact_needs_data(engine):
    _open(engine)
    impact = engine.get("silk_board").impact()
    assert impact["status"] == "insufficient_data"


def test_divergence_is_ghost_minus_actual(engine):
    _open(engine)
    now = datetime.now(timezone.utc)
    for _ in range(3):
        engine.observe(
            "silk_board",
            at=now,
            actual_congestion=0.70,
            actual_speed=22.0,
            ghost_congestion=0.82,
            ghost_speed=15.0,
        )
    trial = engine.get("silk_board")
    assert trial.divergence() == pytest.approx(0.12, abs=1e-6)


def test_impact_always_carries_its_assumptions(engine):
    trial = _open(engine)
    trial.started_at = datetime.now(timezone.utc) - timedelta(minutes=30)
    now = datetime.now(timezone.utc)
    for _ in range(3):
        engine.observe(
            "silk_board",
            at=now,
            actual_congestion=0.70,
            actual_speed=22.0,
            ghost_congestion=0.82,
            ghost_speed=15.0,
        )
    impact = engine.get("silk_board").impact()

    assumptions = impact["assumptions"]
    assert assumptions["counterfactual_is_simulated"] is True
    assert "not an observation" in assumptions["caveat"]
    assert impact["provenance"]["source"] == "simulated"
    # An economic figure must never appear without its inputs.
    assert assumptions["value_of_time_inr_per_person_hour"] == 120.0
    assert assumptions["vehicle_occupancy"] == 1.6
    assert impact["estimated_inr_saved"] > 0


def test_zero_divergence_yields_zero_saving(engine):
    """No intervention effect must not manufacture rupees."""
    trial = _open(engine)
    trial.started_at = datetime.now(timezone.utc) - timedelta(minutes=30)
    now = datetime.now(timezone.utc)
    for _ in range(3):
        engine.observe(
            "silk_board",
            at=now,
            actual_congestion=0.8,
            actual_speed=15.0,
            ghost_congestion=0.8,
            ghost_speed=15.0,
        )
    impact = engine.get("silk_board").impact()
    assert impact["congestion_divergence"] == pytest.approx(0.0)
    assert impact["estimated_inr_saved"] == 0


# ─────────────────────────────────────────────────────────────
# Effect estimation
# ─────────────────────────────────────────────────────────────

def test_effect_estimate_refuses_without_history(engine):
    result = engine.estimate_effect_from_history()
    assert result["status"] == "insufficient_history"
    assert result["estimated_relief"] is None


def _completed(engine, corridor, divergence, arm):
    trial = _open(engine, corridor_id=corridor)
    trial.arm = arm
    now = datetime.now(timezone.utc)
    for _ in range(3):
        trial.actual.add(now, 0.7, 22.0)
        trial.ghost.add(now, 0.7 + divergence, 15.0)
    trial.expires_at = now - timedelta(minutes=1)
    engine.retire_expired()


def test_effect_estimate_without_control_is_not_causal(engine):
    _completed(engine, "a", 0.10, "treatment")
    _completed(engine, "b", 0.14, "treatment")
    result = engine.estimate_effect_from_history()

    assert result["status"] == "estimated"
    assert result["is_causal"] is False
    assert "descriptive only" in result["interpretation"]
    assert result["estimated_relief"] == pytest.approx(0.12, abs=1e-6)


def test_effect_estimate_with_control_is_causal(engine):
    _completed(engine, "a", 0.12, "treatment")
    _completed(engine, "b", 0.12, "treatment")
    _completed(engine, "c", 0.02, "control")
    _completed(engine, "d", 0.02, "control")
    result = engine.estimate_effect_from_history()

    assert result["is_causal"] is True
    assert result["difference_in_differences"] == pytest.approx(0.10, abs=1e-6)
    assert "causal estimate" in result["interpretation"]


def test_confidence_interval_present_with_enough_trials(engine):
    for i, d in enumerate([0.10, 0.12, 0.14, 0.11]):
        _completed(engine, f"c{i}", d, "treatment")
    result = engine.estimate_effect_from_history()
    lo, hi = result["confidence_interval_95"]
    assert lo < result["estimated_relief"] < hi


# ─────────────────────────────────────────────────────────────
# Randomisation
# ─────────────────────────────────────────────────────────────

def test_randomisation_is_off_by_default(engine):
    """
    Withholding a beneficial intervention from a real corridor is a decision
    a human must opt into.
    """
    assert engine.randomise_enabled is False
    assert engine.should_randomise("any") == "treatment"


def test_randomisation_is_stable_within_an_epoch(engine):
    engine.randomise_enabled = True
    a = engine.should_randomise("silk_board", epoch=100)
    b = engine.should_randomise("silk_board", epoch=100)
    assert a == b


def test_randomisation_splits_corridors(engine):
    engine.randomise_enabled = True
    arms = {
        engine.should_randomise(f"corridor_{i}", epoch=7) for i in range(40)
    }
    assert arms == {"treatment", "control"}, "assignment must vary"
