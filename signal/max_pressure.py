"""Queue-based max-pressure controller with configurable safe switching bounds."""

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


class MaxPressureController(SignalController):
    """Serve the phase with greater queued pressure after minimum green."""

    def __init__(
        self,
        min_green_seconds: int = 10,
        max_green_seconds: int = 25,
        switch_margin: float = 0,
        timings: SafetyTimings = SafetyTimings(),
    ) -> None:
        if min_green_seconds < 1 or max_green_seconds < min_green_seconds:
            raise ValueError("Green durations must satisfy 1 <= min <= max.")
        if switch_margin < 0:
            raise ValueError("switch_margin cannot be negative.")
        self.min_green_seconds = min_green_seconds
        self.max_green_seconds = max_green_seconds
        self.switch_margin = switch_margin
        self.timings = timings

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
        pressures = {
            phase: sum(normalized[approach].queue for approach in PHASE_APPROACHES[phase])
            for phase in PHASES
        }
        other: Phase = "east_west" if current_phase == "north_south" else "north_south"

        if emergency_approach is not None:
            target = _phase_for(emergency_approach)
            rule = "emergency-request"
            reason = (
                f"Emergency request selects {target}; shared yellow and all-red "
                "clearance still apply."
            )
        elif elapsed_green_seconds < self.min_green_seconds:
            target = current_phase
            rule = "min-green-hold"
            reason = f"Hold {current_phase} until its {self.min_green_seconds}-second minimum green."
        elif elapsed_green_seconds >= self.max_green_seconds:
            target = other
            rule = "max-green-switch"
            reason = (
                f"Switch to {other}; the {self.max_green_seconds}-second maximum "
                "green is reached."
            )
        elif pressures[other] - pressures[current_phase] > self.switch_margin:
            target = other
            rule = "higher-pressure"
            reason = (
                f"Switch to {other}: pressure {pressures[other]:.2f} exceeds "
                f"{current_phase} pressure {pressures[current_phase]:.2f} by more "
                f"than the {self.switch_margin:.2f} margin."
            )
        else:
            target = current_phase
            rule = "pressure-margin-hold"
            reason = (
                f"Keep {current_phase}: opposing pressure difference "
                f"{pressures[other] - pressures[current_phase]:.2f} does not exceed "
                f"the {self.switch_margin:.2f} margin."
            )

        return ControllerDecision(
            inputs=normalized,
            phase_scores=pressures,
            rule_fired=rule,
            green_seconds=self.min_green_seconds,
            reason=reason,
            requested_phase=target,
        )


def _phase_for(approach: Approach) -> Phase:
    return "north_south" if approach in ("north", "south") else "east_west"