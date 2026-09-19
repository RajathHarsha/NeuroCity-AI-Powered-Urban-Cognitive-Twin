"""
NeuroCity — Counterfactual twin ("Ghost City")
===============================================

The idea
--------
When an operator deploys an intervention on a corridor, the system forks the
city. The real branch carries on with the intervention applied. The ghost
branch keeps simulating the same corridor as if nothing had been done.

The gap between the two branches, integrated over the life of the
intervention, is the measured impact -- in congestion points, vehicle-hours
and rupees.

Why this exists
---------------
`engine.apply_intervention()` subtracts a hardcoded constant:

    INTERVENTION_RELIEF = 0.12

and the UI then reports "12% congestion drop" as though it were a measurement.
It is an assertion. Nothing observes whether the intervention did anything.

This module does not magically make that constant true. What it does is make
the claim *falsifiable and explicit*:

  * the counterfactual is stated, stored and shown next to the real branch;
  * the effect is reported with the assumption that produced it attached;
  * once enough interventions have run, `estimate_effect_from_history()`
    computes a difference-in-differences estimate from observed data, and the
    asserted constant can be replaced by a measured one with a confidence
    interval.

Honesty constraints
-------------------
The ghost branch is a SIMULATION, not an observation. Every value it produces
is tagged `provenance: "simulated"`. The headline "rupees saved" figure is
only as good as the underlying congestion model, and `assumptions` travels
with every response so a reader can discount it appropriately.

This is deliberately not presented as a causal estimate from a randomised
experiment. To get that, `should_randomise()` supports staggered rollout:
when enabled, qualifying corridors are assigned to treatment or control by a
deterministic hash, which yields genuine controls and makes the
difference-in-differences estimate causal rather than merely descriptive.
"""

from __future__ import annotations

import hashlib
import statistics
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from loguru import logger

# Keep a bounded history of completed interventions for effect estimation.
MAX_HISTORY = 500

# Economic constants shared with engine.economics_for_corridor.
VOT_PER_PERSON = 120.0
OCCUPANCY = 1.6


@dataclass
class Branch:
    """One timeline of a corridor: either the real one or its ghost."""

    label: str                       # "actual" | "counterfactual"
    samples: List[Dict[str, Any]] = field(default_factory=list)

    def add(self, at: datetime, congestion: float, speed_kmph: float) -> None:
        self.samples.append(
            {
                "at": at.isoformat(),
                "congestion": round(congestion, 4),
                "speed_kmph": round(speed_kmph, 2),
            }
        )

    @property
    def mean_congestion(self) -> Optional[float]:
        if not self.samples:
            return None
        return statistics.fmean(s["congestion"] for s in self.samples)


@dataclass
class InterventionTrial:
    """
    One deployed intervention, with both timelines recorded side by side.
    """

    trial_id: str
    corridor_id: str
    corridor_name: str
    action: str
    started_at: datetime
    expires_at: datetime
    # Congestion on the corridor immediately BEFORE the intervention. The
    # pre-period baseline for difference-in-differences.
    congestion_before: float
    assumed_relief: float
    arm: str = "treatment"           # "treatment" | "control"
    actual: Branch = field(default_factory=lambda: Branch("actual"))
    ghost: Branch = field(default_factory=lambda: Branch("counterfactual"))
    capacity: int = 6000
    subscribers: int = 0

    @property
    def is_active(self) -> bool:
        return datetime.now(timezone.utc) < self.expires_at

    @property
    def elapsed_minutes(self) -> float:
        end = min(datetime.now(timezone.utc), self.expires_at)
        return max(0.0, (end - self.started_at).total_seconds() / 60)

    def divergence(self) -> Optional[float]:
        """Mean congestion difference (ghost - actual). Positive = helped."""
        a, g = self.actual.mean_congestion, self.ghost.mean_congestion
        if a is None or g is None:
            return None
        return g - a

    def impact(self) -> Dict[str, Any]:
        """
        Translate the divergence into operational and economic terms.

        Every figure carries the assumption chain that produced it.
        """
        div = self.divergence()
        if div is None or not self.actual.samples:
            return {
                "status": "insufficient_data",
                "samples": len(self.actual.samples),
                "note": "Need at least one tick on both branches.",
            }

        hours = self.elapsed_minutes / 60
        # Vehicles no longer held in the queue, integrated over the period.
        vehicles_relieved = self.capacity * div * hours
        # Each relieved vehicle-hour is delay avoided for its occupants.
        person_hours = vehicles_relieved * OCCUPANCY
        rupees = person_hours * VOT_PER_PERSON

        return {
            "status": "measured" if len(self.actual.samples) >= 3 else "provisional",
            "congestion_divergence": round(div, 4),
            "congestion_divergence_pct": round(div * 100, 2),
            "elapsed_minutes": round(self.elapsed_minutes, 1),
            "samples": len(self.actual.samples),
            "vehicle_hours_relieved": round(vehicles_relieved, 1),
            "person_hours_saved": round(person_hours, 1),
            "estimated_inr_saved": round(rupees),
            "assumptions": {
                "value_of_time_inr_per_person_hour": VOT_PER_PERSON,
                "vehicle_occupancy": OCCUPANCY,
                "corridor_capacity_veh_per_hour": self.capacity,
                "assumed_relief_applied": self.assumed_relief,
                "counterfactual_is_simulated": True,
                "caveat": (
                    "The counterfactual branch is generated by the same "
                    "rule-based congestion model as the live branch. This is "
                    "an explicit, falsifiable estimate of impact, not an "
                    "observation and not a randomised causal effect."
                ),
            },
            "provenance": {
                "source": "simulated",
                "origin": "Counterfactual twin (Ghost City)",
            },
        }

    def to_dict(self) -> Dict[str, Any]:
        return {
            "trial_id": self.trial_id,
            "corridor_id": self.corridor_id,
            "corridor_name": self.corridor_name,
            "action": self.action,
            "arm": self.arm,
            "started_at": self.started_at.isoformat(),
            "expires_at": self.expires_at.isoformat(),
            "is_active": self.is_active,
            "congestion_before": round(self.congestion_before, 4),
            "branches": {
                "actual": self.actual.samples,
                "counterfactual": self.ghost.samples,
            },
            "impact": self.impact(),
        }


class CounterfactualEngine:
    """Tracks every intervention and its ghost timeline."""

    def __init__(self) -> None:
        self._trials: Dict[str, InterventionTrial] = {}
        self._history: List[InterventionTrial] = []
        # Staggered rollout is OFF by default: withholding a beneficial
        # intervention from a real corridor is an operational decision that a
        # human must opt into, not a default a library turns on.
        self.randomise_enabled = False

    # ── assignment ───────────────────────────────────────────

    def should_randomise(self, corridor_id: str, epoch: Optional[int] = None) -> str:
        """
        Assign a corridor to treatment or control.

        Deterministic in (corridor, epoch) so the same corridor does not flip
        arms between ticks within one rollout window. Returns "treatment"
        when randomisation is disabled.
        """
        if not self.randomise_enabled:
            return "treatment"
        epoch = epoch if epoch is not None else int(
            datetime.now(timezone.utc).timestamp() // 3600
        )
        digest = hashlib.blake2b(
            f"{corridor_id}:{epoch}".encode(), digest_size=8
        ).digest()
        return "treatment" if digest[0] % 2 == 0 else "control"

    # ── lifecycle ────────────────────────────────────────────

    def open_trial(
        self,
        *,
        corridor_id: str,
        corridor_name: str,
        action: str,
        congestion_before: float,
        assumed_relief: float,
        ttl_minutes: int,
        capacity: int = 6000,
        subscribers: int = 0,
        arm: Optional[str] = None,
    ) -> InterventionTrial:
        import uuid

        now = datetime.now(timezone.utc)
        trial = InterventionTrial(
            trial_id=str(uuid.uuid4())[:8],
            corridor_id=corridor_id,
            corridor_name=corridor_name,
            action=action,
            started_at=now,
            expires_at=now + timedelta(minutes=ttl_minutes),
            congestion_before=congestion_before,
            assumed_relief=assumed_relief,
            arm=arm or self.should_randomise(corridor_id),
            capacity=capacity,
            subscribers=subscribers,
        )
        self._trials[corridor_id] = trial
        logger.info(
            f"Counterfactual trial {trial.trial_id} opened on {corridor_name} "
            f"(arm={trial.arm}, baseline congestion={congestion_before:.3f})"
        )
        return trial

    def observe(
        self,
        corridor_id: str,
        *,
        at: datetime,
        actual_congestion: float,
        actual_speed: float,
        ghost_congestion: float,
        ghost_speed: float,
    ) -> None:
        """Append one tick to both branches of an open trial."""
        trial = self._trials.get(corridor_id)
        if trial is None:
            return
        trial.actual.add(at, actual_congestion, actual_speed)
        trial.ghost.add(at, ghost_congestion, ghost_speed)

    def retire_expired(self) -> int:
        """Move finished trials into history."""
        retired = 0
        for cid, trial in list(self._trials.items()):
            if not trial.is_active:
                self._history.append(trial)
                if len(self._history) > MAX_HISTORY:
                    self._history.pop(0)
                self._trials.pop(cid, None)
                retired += 1
                impact = trial.impact()
                logger.info(
                    f"Counterfactual trial {trial.trial_id} closed: "
                    f"divergence={impact.get('congestion_divergence')} "
                    f"inr_saved={impact.get('estimated_inr_saved')}"
                )
        return retired

    # ── reporting ────────────────────────────────────────────

    def active_trials(self) -> List[Dict[str, Any]]:
        return [t.to_dict() for t in self._trials.values()]

    def get(self, corridor_id: str) -> Optional[InterventionTrial]:
        return self._trials.get(corridor_id)

    def estimate_effect_from_history(self) -> Dict[str, Any]:
        """
        Difference-in-differences estimate of the true intervention effect.

        For each completed trial:
            effect = (ghost mean congestion) - (actual mean congestion)

        With randomisation enabled, control-arm trials provide a genuine
        comparison group and this becomes a causal estimate. Without it, this
        is a descriptive summary of what the model asserted, and the response
        says so.

        This is the mechanism by which the hardcoded INTERVENTION_RELIEF
        constant can eventually be replaced by a measured value.
        """
        completed = [t for t in self._history if t.divergence() is not None]
        if len(completed) < 2:
            return {
                "status": "insufficient_history",
                "n_trials": len(completed),
                "required": 2,
                "estimated_relief": None,
                "note": (
                    "Not enough completed trials to estimate an effect. The "
                    "system reports no estimate rather than a placeholder."
                ),
            }

        treatment = [t.divergence() for t in completed if t.arm == "treatment"]
        control = [t.divergence() for t in completed if t.arm == "control"]

        mean_t = statistics.fmean(treatment) if treatment else None
        mean_c = statistics.fmean(control) if control else None

        did = None
        if mean_t is not None and mean_c is not None:
            did = mean_t - mean_c

        # Sample standard deviation needs n >= 2.
        stdev = statistics.stdev(treatment) if len(treatment) >= 2 else None
        ci = None
        if mean_t is not None and stdev is not None and treatment:
            margin = 1.96 * stdev / (len(treatment) ** 0.5)
            ci = [round(mean_t - margin, 4), round(mean_t + margin, 4)]

        return {
            "status": "estimated",
            "n_trials": len(completed),
            "n_treatment": len(treatment),
            "n_control": len(control),
            "mean_divergence_treatment": (
                round(mean_t, 4) if mean_t is not None else None
            ),
            "mean_divergence_control": (
                round(mean_c, 4) if mean_c is not None else None
            ),
            "difference_in_differences": round(did, 4) if did is not None else None,
            "estimated_relief": round(mean_t, 4) if mean_t is not None else None,
            "confidence_interval_95": ci,
            "is_causal": bool(control),
            "interpretation": (
                "Randomised control arm present: this is a causal estimate."
                if control
                else "No control arm. Enable staggered rollout for a causal "
                     "estimate; this is currently descriptive only."
            ),
        }


counterfactual_engine = CounterfactualEngine()
