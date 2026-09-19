"""
NeuroCity — City Brain Router
==============================
Public read endpoints over the fused CityState. All return the latest 60s
snapshot; if the engine hasn't ticked yet, they build one on demand so the
endpoint is never empty.
"""

from fastapi import APIRouter, Depends

from app.brain import engine
from app.core.dependencies import require_planner
from app.models.postgres.user import User

router = APIRouter(prefix="/brain", tags=["brain"])


async def _state() -> dict:
    latest = engine.get_latest()
    if latest is None:
        latest = await engine.refresh()
    return latest


@router.get("/citystate", summary="Full fused CityState (traffic, transit, crowd, economics)")
async def city_state():
    return await _state()


@router.get("/events", summary="Correlated compound events (Perfect Storm, Cascade)")
async def correlated_events():
    s = await _state()
    return {
        "timestamp": s["timestamp"],
        "events": s["correlated_events"],
        "predicted_jams": s["predicted_jams"],
        "count": len(s["correlated_events"]),
    }


@router.get("/economics", summary="Economic v2 loss breakdown")
async def economics():
    s = await _state()
    return {"timestamp": s["timestamp"], **s["economics"]}


@router.get("/counterfactual", summary="All open counterfactual trials")
async def counterfactual_trials():
    """
    Every intervention currently running, with both timelines.

    Each trial carries an `actual` branch and a `counterfactual` ("ghost")
    branch. The divergence between them is the estimated impact of the
    intervention -- stated explicitly, with its assumptions attached, instead
    of the previous behaviour of asserting a fixed 12% improvement.
    """
    from app.brain.counterfactual import counterfactual_engine

    trials = counterfactual_engine.active_trials()
    return {
        "trials": trials,
        "count": len(trials),
        "effect_estimate": counterfactual_engine.estimate_effect_from_history(),
    }


@router.get(
    "/counterfactual/{corridor_id}",
    summary="Counterfactual trial for one corridor",
)
async def counterfactual_for_corridor(corridor_id: str):
    from app.brain.counterfactual import counterfactual_engine

    trial = counterfactual_engine.get(corridor_id)
    if trial is None:
        return {
            "corridor_id": corridor_id,
            "trial": None,
            "note": "No intervention is currently running on this corridor.",
        }
    return {"corridor_id": corridor_id, "trial": trial.to_dict()}


@router.get(
    "/intervention-effect",
    summary="Measured effect of interventions across all completed trials",
)
async def intervention_effect():
    """
    Difference-in-differences estimate of what interventions actually do.

    This is the mechanism for replacing the hardcoded INTERVENTION_RELIEF
    constant with a measured value. Until enough trials have completed it
    reports `insufficient_history` rather than a placeholder number.
    """
    from app.brain.counterfactual import counterfactual_engine
    from app.brain.engine import INTERVENTION_RELIEF

    estimate = counterfactual_engine.estimate_effect_from_history()
    return {
        "assumed_relief_in_use": INTERVENTION_RELIEF,
        "measured_estimate": estimate,
        "note": (
            "The model currently applies the assumed value. Once "
            "measured_estimate reports status 'estimated' with a control arm, "
            "INTERVENTION_RELIEF should be replaced by estimated_relief."
        ),
    }


@router.post(
    "/intervene/{corridor_id}",
    summary="Deploy an intervention and fork a counterfactual",
)
async def intervene(
    corridor_id: str,
    current_user: User = Depends(require_planner),
):
    """
    Apply signal retiming plus a citizen advisory to one corridor.

    Requires planner rights: this action is described to citizens as
    dispatching an advisory to tens of thousands of subscribers.
    """
    from app.brain.engine import apply_intervention

    result = apply_intervention(corridor_id)
    result["deployed_by"] = current_user.email
    return result


@router.get("/whatsapp", summary="Proactive WhatsApp alert queue")
async def whatsapp():
    s = await _state()
    return {"timestamp": s["timestamp"], "alerts": s["whatsapp"], "count": len(s["whatsapp"])}


@router.post("/refresh", summary="Force an immediate CityState rebuild")
async def refresh(current_user: User = Depends(require_planner)):
    """
    Rebuild the CityState immediately.

    This was previously an unauthenticated GET. That combination was a
    problem: GET implies safe and idempotent, so link prefetchers, crawlers
    and browser preconnect logic would trigger it, and each call mutates
    server state and issues outbound TomTom and OpenWeather requests. On a
    free API tier that is a quota-exhaustion vector that silently degrades
    the whole live-data layer. It is now POST and requires planner rights.
    """
    s = await engine.refresh()
    return {
        "tick": s["tick"],
        "timestamp": s["timestamp"],
        "events": len(s["correlated_events"]),
        "refreshed_by": current_user.email,
    }
