"""
Tests for the prediction service.

The central assertion in this file is that the service CANNOT report an
accuracy figure it did not read from an artifact. That is the regression that
matters: the previous implementation hardcoded test_r2=0.9864 and
is_ready=True, so a rule-based heuristic was presented to operators as a
98.64%-accurate ML model.
"""

import pytest

from app.services.prediction_service import PredictionService


@pytest.fixture
def service(tmp_path, monkeypatch):
    """A service pointed at an empty model directory (no trained artifacts)."""
    import app.services.prediction_service as mod

    monkeypatch.setattr(mod, "ML_DIR", tmp_path / "models")
    monkeypatch.setattr(mod, "EVAL_DIR", tmp_path / "eval")
    return PredictionService()


# ─────────────────────────────────────────────────────────────
# Honesty guarantees
# ─────────────────────────────────────────────────────────────

def test_no_model_means_no_metrics(service):
    """With no artifact on disk, every metric must be None."""
    info = service.model_info()
    assert info["using_ml_model"] is False
    assert info["is_ready"] is False
    assert info["active_engine"] == "heuristic"
    assert info["test_r2"] is None
    assert info["test_mae"] is None
    assert info["test_rmse"] is None
    assert info["metrics_source"] is None


def test_no_model_never_reports_the_old_hardcoded_figures(service):
    """Explicit guard against the exact values that were hardcoded."""
    info = service.model_info()
    assert info["test_r2"] != 0.9864
    assert info["test_mae"] != 144.7232


def test_model_info_discloses_training_corpus(service):
    """
    The corpus is a US freeway dataset while the app serves Bengaluru.
    That mismatch must be stated in the API, not buried in a docstring.
    """
    corpus = service.model_info()["training_corpus"]
    assert corpus["is_local_to_serving_city"] is False
    assert "Minneapolis" in corpus["location"]
    assert corpus["n_rows"] == 48204


def test_load_error_is_surfaced(service):
    """
    When no model can be served, the reason must reach the API rather than
    being swallowed into a silent heuristic fallback.

    The exact message varies by failure mode (no artifact on disk vs joblib
    missing), so assert that a reason is reported and that the response stays
    internally consistent -- not the specific wording.
    """
    info = service.model_info()
    assert info["load_error"], "a load failure must be reported to the caller"
    assert info["using_ml_model"] is False
    assert info["is_ready"] is False
    assert info["test_r2"] is None


# ─────────────────────────────────────────────────────────────
# Heuristic behaviour
# ─────────────────────────────────────────────────────────────

def test_heuristic_peak_exceeds_night():
    peak = PredictionService.heuristic_flow(hour=9, day_of_week=1)
    night = PredictionService.heuristic_flow(hour=3, day_of_week=1)
    assert peak > night


def test_heuristic_rain_reduces_flow():
    clear = PredictionService.heuristic_flow(9, 1, weather="clear")
    rain = PredictionService.heuristic_flow(9, 1, weather="rain")
    assert rain < clear


def test_heuristic_weekend_flattens_peak():
    weekday = PredictionService.heuristic_flow(9, 1)
    weekend = PredictionService.heuristic_flow(9, 5)
    assert weekend < weekday


def test_heuristic_is_always_positive():
    for hour in range(24):
        for dow in range(7):
            assert PredictionService.heuristic_flow(hour, dow) > 0


def test_heuristic_is_deterministic():
    """No Math.random-style nondeterminism: same inputs, same output."""
    a = PredictionService.heuristic_flow(17, 2, 3000, "rain")
    b = PredictionService.heuristic_flow(17, 2, 3000, "rain")
    assert a == b


# ─────────────────────────────────────────────────────────────
# Prediction path
# ─────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_predict_falls_back_and_says_so(service):
    result = await service.predict(features={}, hour=9, day_of_week=1)
    assert result["engine"] == "heuristic"
    assert result["is_ml_model"] is False
    assert result["predicted_flow"] > 0
    # The response must not imply learned accuracy.
    assert "no trained model" in result["confidence_basis"].lower()


@pytest.mark.asyncio
async def test_predict_never_raises_on_empty_input(service):
    result = await service.predict(features={}, hour=0, day_of_week=0)
    assert result["predicted_flow"] >= 0


# ─────────────────────────────────────────────────────────────
# Feature construction
# ─────────────────────────────────────────────────────────────

def test_build_features_omits_fabricated_columns(service):
    """
    speed_lag_1h / occupancy_lag_1h were previously injected as the constants
    30.0 and 0.5 -- constants for the model's two highest-weighted inputs.
    They must not be emitted at all now.
    """
    feats = service.build_features(9, 1, current_flow=3000, weather="clear")
    assert "speed_lag_1h" not in feats
    assert "occupancy_lag_1h" not in feats
    assert "speed_lag_24h" not in feats


def test_build_features_only_sets_known_lag(service):
    """
    A single observed flow legitimately gives flow_lag_1h and nothing else.
    Previously all four flow lags were set to the same value.
    """
    feats = service.build_features(9, 1, current_flow=3000, weather="clear")
    assert feats["flow_lag_1h"] == 3000
    assert "flow_lag_2h" not in feats
    assert "flow_lag_24h" not in feats
    assert "flow_lag_168h" not in feats


def test_build_features_cyclical_encoding_is_sane(service):
    midnight = service.build_features(0, 0, None, "clear")
    assert midnight["hour_sin"] == pytest.approx(0.0, abs=1e-9)
    assert midnight["hour_cos"] == pytest.approx(1.0, abs=1e-9)


def test_build_features_marks_weekend_and_rush(service):
    weekend = service.build_features(9, 6, None, "clear")
    assert weekend["is_weekend"] == 1.0
    assert weekend["is_rush_hour"] == 1.0

    weekday_offpeak = service.build_features(14, 2, None, "clear")
    assert weekday_offpeak["is_weekend"] == 0.0
    assert weekday_offpeak["is_rush_hour"] == 0.0


def test_vectorize_reports_missing_features(service):
    """
    Feature order comes from the artifact. With no artifact the column list is
    empty, so vectorize yields an empty row rather than guessing an order.
    """
    X, missing = service.vectorize({"hour_sin": 0.5})
    assert X.shape == (1, 0)
    assert missing == []


# ─────────────────────────────────────────────────────────────
# Congestion labelling
# ─────────────────────────────────────────────────────────────

@pytest.mark.parametrize(
    "hour,dow,weather,expected",
    [
        (3, 1, "clear", "low"),
        (9, 1, "clear", "high"),
        (9, 1, "rain", "severe"),
        (14, 1, "clear", "moderate"),
        (14, 1, "rain", "high"),
    ],
)
def test_congestion_level(hour, dow, weather, expected):
    assert PredictionService.congestion_level(hour, dow, weather) == expected
