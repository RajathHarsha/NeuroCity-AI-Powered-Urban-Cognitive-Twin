"""
Tests for the WebSocket CityState projections.

Regression target: both broadcasters previously emitted `random.randint()`,
so the dashboard's live tiles were unrelated to anything the system had
measured, while the City Brain computed a full CityState every 60s and
discarded it.
"""

import pytest

from app.routers import ws


@pytest.fixture
def city_state():
    return {
        "timestamp": "2026-01-01T10:00:00+00:00",
        "tick": 12345,
        "traffic": [
            {
                "id": "silk_board",
                "name": "Silk Board",
                "capacity": 6000,
                "congestion": 0.9,
                "speed_kmph": 12.5,
                "level": "severe",
                "real_incidents_nearby": 2,
                "intervention_active": False,
            },
            {
                "id": "hebbal",
                "name": "Hebbal Flyover",
                "capacity": 6500,
                "congestion": 0.3,
                "speed_kmph": 40.0,
                "level": "free",
                "real_incidents_nearby": 0,
                "intervention_active": True,
            },
        ],
        "correlated_events": [{"id": "storm-silk_board"}],
        "predicted_jams": [{"corridor": "silk_board"}],
        "real_incident_count": 7,
        "air_quality": {"city_pm25": 58.0},
        "economics": {"total_inr_per_hr": 1_234_567},
    }


def test_pulse_is_derived_from_state_not_random(city_state):
    """Same state in, same numbers out. Twice."""
    a = ws.project_city_pulse(city_state)
    b = ws.project_city_pulse(city_state)
    assert a["data"] == b["data"]


def test_pulse_totals_match_the_corridors(city_state):
    pulse = ws.project_city_pulse(city_state)["data"]
    # 6000*0.9 + 6500*0.3 = 5400 + 1950
    assert pulse["total_flow"] == 7350
    assert pulse["zones_congested"] == 1          # only silk_board >= 0.6
    assert pulse["active_incidents"] == 7         # measured, from TomTom
    assert pulse["avg_aqi"] == 58.0
    assert pulse["active_alerts"] == 1
    assert pulse["economic_loss_inr_per_hr"] == 1_234_567


def test_pulse_declares_provenance(city_state):
    """
    Operators must be able to tell measured values from simulated ones.
    """
    prov = ws.project_city_pulse(city_state)["provenance"]
    assert "active_incidents" in prov["measured"]
    assert "avg_aqi" in prov["measured"]
    assert "total_flow" in prov["simulated"]
    assert "zones_congested" in prov["simulated"]


def test_missing_state_yields_nulls_not_zeros():
    """
    A zero-filled pulse is indistinguishable from a genuinely quiet city.
    Before the first tick the payload must be explicitly null.
    """
    empty = ws._empty_pulse("not ticked yet")
    assert empty["data"] is None
    assert empty["provenance"]["source"] == "stale"


def test_sensor_batch_covers_every_corridor(city_state):
    batch = ws.project_sensor_batch(city_state)
    assert len(batch["readings"]) == len(city_state["traffic"])
    names = {r["zone"] for r in batch["readings"]}
    assert names == {"Silk Board", "Hebbal Flyover"}


def test_sensor_batch_preserves_intervention_flag(city_state):
    batch = ws.project_sensor_batch(city_state)
    hebbal = next(r for r in batch["readings"] if r["corridor_id"] == "hebbal")
    assert hebbal["intervention_active"] is True


def test_sensor_batch_declares_provenance(city_state):
    prov = ws.project_sensor_batch(city_state)["provenance"]
    assert "pm25" in prov["measured"]
    assert "congestion" in prov["simulated"]


# ─────────────────────────────────────────────────────────────
# Connection manager
# ─────────────────────────────────────────────────────────────

def test_manager_tracks_per_client_counts():
    m = ws.ConnectionManager()
    sentinel_a, sentinel_b = object(), object()

    m.connect(sentinel_a, "city_pulse", "1.2.3.4")
    m.connect(sentinel_b, "city_pulse", "1.2.3.4")
    assert m.per_client["1.2.3.4"] == 2
    assert m.total == 2

    m.disconnect(sentinel_a, "city_pulse", "1.2.3.4")
    assert m.per_client["1.2.3.4"] == 1
    assert m.total == 1

    m.disconnect(sentinel_b, "city_pulse", "1.2.3.4")
    assert "1.2.3.4" not in m.per_client
    assert m.total == 0


def test_manager_move_between_channels():
    m = ws.ConnectionManager()
    sock = object()
    m.connect(sock, "city_pulse", "ip")
    m.move(sock, "city_pulse", "alerts")
    assert sock not in m.channels["city_pulse"]
    assert sock in m.channels["alerts"]


def test_disconnect_is_idempotent():
    m = ws.ConnectionManager()
    sock = object()
    m.connect(sock, "city_pulse", "ip")
    m.disconnect(sock, "city_pulse", "ip")
    m.disconnect(sock, "city_pulse", "ip")  # must not raise or go negative
    assert m.total == 0
