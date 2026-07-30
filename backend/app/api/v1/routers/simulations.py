"""NeuroCity — Simulations Router
=================================
Endpoints:
    GET    /api/v1/simulations           List simulations (PUBLIC)
    GET    /api/v1/simulations/{id}      Get single simulation (PUBLIC)
    POST   /api/v1/simulations           Create simulation (planner+)
    DELETE /api/v1/simulations/{id}      Delete simulation (admin)
"""

import uuid
from typing import Optional
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from loguru import logger

from app.db.postgres import get_db
from app.models.postgres.user import User
from app.models.postgres.simulation import Simulation
from app.core.dependencies import (
    get_current_active_user,
    get_current_user_optional,
    require_planner,
    require_admin,
    PaginationParams,
)
from app.schemas.simulation import (
    SimulationCreate, SimulationResponse, SimulationListResponse,
)

router = APIRouter(prefix="/simulations", tags=["Simulations"])


@router.get(
    "",
    response_model=SimulationListResponse,
    summary="List all simulations",
)
async def list_simulations(
    pagination: PaginationParams = Depends(),
    db: AsyncSession = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user_optional),
) -> SimulationListResponse:
    """List all simulations, most recent first. PUBLIC endpoint."""
    total = (await db.execute(select(func.count(Simulation.id)))).scalar_one()

    result = await db.execute(
        select(Simulation)
        .order_by(Simulation.created_at.desc())
        .offset(pagination.skip).limit(pagination.limit)
    )
    sims = result.scalars().all()

    return SimulationListResponse(
        total=total,
        simulations=[SimulationResponse.model_validate(s) for s in sims],
    )


@router.get(
    "/{simulation_id}",
    response_model=SimulationResponse,
    summary="Get a single simulation",
)
async def get_simulation(
    simulation_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user_optional),
) -> SimulationResponse:
    """Get a single simulation by ID. PUBLIC endpoint."""
    result = await db.execute(
        select(Simulation).where(Simulation.id == simulation_id)
    )
    sim = result.scalar_one_or_none()
    if sim is None:
        raise HTTPException(status_code=404, detail="Simulation not found")
    return SimulationResponse.model_validate(sim)


@router.post(
    "",
    response_model=SimulationResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create and run a scenario simulation (Planner+)",
)
async def create_simulation(
    sim_data: SimulationCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_planner),
) -> SimulationResponse:
    """
    Create a new scenario simulation.

    The simulation is created with status='pending'.
    In Phase 8 (RL), a Celery worker will pick it up and run it.
    For now, it runs a simple rule-based estimate synchronously.

    - **name**: Human-readable name for this simulation
    - **scenario_json**: Defines the scenario (zone closures, events, weather)
    """
    import time

    sim = Simulation(
        created_by=current_user.id,
        name=sim_data.name,
        description=sim_data.description,
        scenario_json=sim_data.scenario_json,
        status="running",
    )
    db.add(sim)
    await db.flush()
    await db.refresh(sim)

    # Simple synchronous simulation for Phase 4
    # Phase 8 will replace this with the SUMO + RL engine
    start_time = time.time()

    try:
        scenario = sim_data.scenario_json or {}
        event_type = scenario.get("event_type", "road_closure")
        affected_zones = scenario.get("affected_zones", [])
        duration_hours = scenario.get("duration_hours", 2)

        # Rule-based impact estimate
        congestion_increase = {
            "road_closure": 0.35,
            "festival": 0.50,
            "protest": 0.45,
            "sports_event": 0.60,
            "construction": 0.20,
            "monsoon": 0.40,
        }.get(event_type, 0.25)

        result_json = {
            "event_type": event_type,
            "affected_zones": affected_zones,
            "duration_hours": duration_hours,
            "estimated_congestion_increase_pct": round(
                congestion_increase * 100, 1
            ),
            "estimated_additional_vehicles": round(
                congestion_increase * 3264 * duration_hours
            ),
            "recommendation": (
                f"Expect {congestion_increase*100:.0f}% increase in congestion "
                f"across {len(affected_zones)} zone(s) for {duration_hours} hours. "
                "Deploy traffic officers at key intersections."
            ),
            "model": "rule_based_v1",
            "note": "Full RL simulation available in Phase 8",
        }

        narrative = (
            f"Scenario: {event_type.replace('_', ' ').title()} "
            f"affecting {len(affected_zones)} zone(s). "
            f"Expected congestion increase: {congestion_increase*100:.0f}%. "
            f"Duration: {duration_hours} hours. "
            "Recommendation: Pre-position traffic management resources "
            "30 minutes before the event begins."
        )

        duration_sec = int(time.time() - start_time)

        sim.result_json = result_json
        sim.llm_narrative = narrative
        sim.status = "completed"
        sim.completed_at = datetime.now(timezone.utc)
        sim.duration_sec = duration_sec

    except Exception as e:
        sim.status = "failed"
        sim.error_message = str(e)
        sim.completed_at = datetime.now(timezone.utc)
        logger.error(f"Simulation {sim.id} failed: {e}")

    await db.flush()
    await db.refresh(sim)

    logger.info(
        f"Simulation '{sim.name}' completed "
        f"(status={sim.status}) by {current_user.email}"
    )
    return SimulationResponse.model_validate(sim)


@router.delete(
    "/{simulation_id}",
    response_model=dict,
    summary="Delete a simulation (Admin only)",
)
async def delete_simulation(
    simulation_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_admin),
) -> dict:
    """Delete a simulation record. Admin only."""
    result = await db.execute(
        select(Simulation).where(Simulation.id == simulation_id)
    )
    sim = result.scalar_one_or_none()
    if sim is None:
        raise HTTPException(status_code=404, detail="Simulation not found")

    await db.delete(sim)
    return {"success": True, "message": "Simulation deleted"}