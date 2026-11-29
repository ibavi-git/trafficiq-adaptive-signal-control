"""Explainable queue-, count-, and wait-based adaptive signal policy."""

from __future__ import annotations

from .base import (
    APPROACHES,
    PHASES,
    PHASE_APPROACHES,
    Approach,
    ApproachDemand,
    ControllerDecision,
    DemandInputs,
    Phase,
    SafetyTimings,
    SignalController,
)


class AdaptiveRulesController(SignalController):
    """Choose a green using demand scores, green bounds, and a starvation guard."""

    def __init__(
        self,
        min_green_seconds: int = 10,
        max_green_seconds: int = 60,
        timings: SafetyTimings = SafetyTimings(),
        starvation_guard_seconds: int = 120,
        switch_margin: float = 0,
    ) -> None:
        if min_green_seconds < 1 or max_green_seconds < min_green_seconds:
            raise ValueError("Green durations must satisfy 1 <= min <= max.")
        if starvation_guard_seconds < 1:
            raise ValueError("starvation_guard_seconds must be at least one.")
        if switch_margin < 0:
            raise ValueError("switch_margin cannot be negative.")
        self.min_green_seconds = min_green_seconds
        self.max_green_seconds = max_green_seconds
        self.timings = timings
        self.starvation_guard_seconds = starvation_guard_seconds
        self.switch_margin = switch_margin

    def decide(
        self,
        inputs: DemandInputs,
        current_phase: Phase,
        elapsed_green_seconds: int,
        emergency_approach: Approach | None = None,
    ) -> ControllerDecision:
        if elapsed_green_seconds < 0:
            raise ValueError("elapsed_green_seconds cannot be negative.")
        normalized = {
            approach: inputs.get(approach, ApproachDemand())
            for approach in APPROACHES
        }
        scores = {
            phase: sum(
                _score(normalized[approach], self.starvation_guard_seconds)
                for approach in PHASE_APPROACHES[phase]
            )
            for phase in PHASES
        }
        target, rule, reason = _select_phase(
            normalized,
            scores,
            current_phase,
            elapsed_green_seconds,
            self.min_green_seconds,
            self.max_green_seconds,
            self.starvation_guard_seconds,
            self.switch_margin,
            emergency_approach,
        )

        green_seconds = _green_duration(
            scores[target], self.min_green_seconds, self.max_green_seconds
        )
        return ControllerDecision(
            inputs=normalized,
            phase_scores=scores,
            rule_fired=rule,
            green_seconds=green_seconds,
            reason=reason,
            requested_phase=target,
        )


def _score(demand: ApproachDemand, starvation_guard_seconds: int) -> float:
    bounded_wait = min(demand.wait, starvation_guard_seconds)
    return demand.count * 1.5 + demand.queue * 2.0 + bounded_wait * 0.15


def _select_phase(
    inputs: dict[Approach, ApproachDemand],
    scores: dict[Phase, float],
    current: Phase,
    elapsed: int,
    minimum: int,
    maximum: int,
    starvation_guard: int,
    switch_margin: float,
    emergency: Approach | None,
) -> tuple[Phase, str, str]:
    if emergency is not None:
        target = _phase_for(emergency)
        return (
            target,
            "emergency-request",
            f"Emergency request for {emergency} selects {target}; "
            "yellow and all-red clearance still apply.",
        )
    if elapsed < minimum:
        return current, "min-green-hold", f"Hold {current} until minimum green."
    if elapsed >= maximum:
        target = _other_phase(current)
        return target, "max-green-switch", f"Switch; {maximum}-second maximum green reached."

    starved = _starved_approach(inputs, current, starvation_guard)
    if starved is not None:
        target = _phase_for(starved)
        return target, "starvation-guard", f"{starved} reached the wait threshold; serve it."
    other = _other_phase(current)
    if scores[other] <= scores[current] + switch_margin:
        return (
            current,
            "switch-margin-hold",
            f"Keep {current}: {other} score ({scores[other]:.2f}) does not exceed "
            f"the current score ({scores[current]:.2f}) by the "
            f"{switch_margin:.2f} switch margin.",
        )
    target = other
    return (
        target,
        "higher-demand-score",
        f"Switch to {target}: its score ({scores[target]:.2f}) exceeds "
        f"{current} ({scores[current]:.2f}) by more than the "
        f"{switch_margin:.2f} switch margin.",
    )


def _starved_approach(
    inputs: dict[Approach, ApproachDemand],
    current: Phase,
    threshold: int,
) -> Approach | None:
    for approach in APPROACHES:
        demand = inputs[approach]
        if demand.wait >= threshold and _phase_for(approach) != current:
            return approach
    return None


def _green_duration(score: float, minimum: int, maximum: int) -> int:
    fraction = score / (score + 10) if score else 0
    return round(minimum + (maximum - minimum) * fraction)


def _phase_for(approach: Approach) -> Phase:
    return "north_south" if approach in ("north", "south") else "east_west"


def _other_phase(phase: Phase) -> Phase:
    return "east_west" if phase == "north_south" else "north_south"
