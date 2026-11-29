"""Deterministic fixed-time baseline controller."""

from __future__ import annotations

from .base import (
    APPROACHES,
    PHASES,
    Approach,
    ApproachDemand,
    ControllerDecision,
    DemandInputs,
    Phase,
    SafetyTimings,
    SignalController,
)


class FixedTimeController(SignalController):
    """Alternate equally timed north-south and east-west greens."""

    def __init__(
        self,
        green_seconds: int = 20,
        timings: SafetyTimings = SafetyTimings(),
    ) -> None:
        if green_seconds < 1:
            raise ValueError("green_seconds must be at least one.")
        self.green_seconds = green_seconds
        self.timings = timings

    def decide(
        self,
        inputs: DemandInputs,
        current_phase: Phase,
        elapsed_green_seconds: int,
        emergency_approach: Approach | None = None,
    ) -> ControllerDecision:
        normalized = _complete_inputs(inputs)
        if emergency_approach is not None:
            requested = (
                "north_south"
                if emergency_approach in ("north", "south")
                else "east_west"
            )
            rule = "emergency-request"
            reason = f"Emergency request for {emergency_approach} selects {requested}."
        elif elapsed_green_seconds >= self.green_seconds:
            requested = _other_phase(current_phase)
            rule = "fixed-cycle-expired"
            reason = f"The {self.green_seconds}-second fixed green elapsed."
        else:
            requested = current_phase
            rule = "fixed-green-hold"
            reason = "The current fixed-time green has not elapsed."

        return ControllerDecision(
            inputs=normalized,
            phase_scores={phase: 0.0 for phase in PHASES},
            rule_fired=rule,
            green_seconds=self.green_seconds,
            reason=reason,
            requested_phase=requested,
        )


def _other_phase(phase: Phase) -> Phase:
    return "east_west" if phase == "north_south" else "north_south"


def _complete_inputs(inputs: DemandInputs) -> dict[Approach, ApproachDemand]:
    return {approach: inputs.get(approach, ApproachDemand()) for approach in APPROACHES}
