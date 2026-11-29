"""Shared signal-controller types and safe phase-change handling."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from math import isfinite
from typing import Literal, Mapping

Approach = Literal["north", "south", "east", "west"]
Phase = Literal["north_south", "east_west"]
Stage = Literal["green", "yellow", "all_red"]

APPROACHES: tuple[Approach, ...] = ("north", "south", "east", "west")
PHASES: tuple[Phase, ...] = ("north_south", "east_west")
PHASE_APPROACHES: dict[Phase, tuple[Approach, Approach]] = {
    "north_south": ("north", "south"),
    "east_west": ("east", "west"),
}


@dataclass(frozen=True)
class ApproachDemand:
    """Observed demand on one approach."""

    queue: float = 0
    count: float = 0
    wait: float = 0

    def __post_init__(self) -> None:
        values = (self.queue, self.count, self.wait)
        if any(not isfinite(value) or value < 0 for value in values):
            raise ValueError("Demand values must be finite and nonnegative.")


DemandInputs = Mapping[Approach, ApproachDemand]


@dataclass(frozen=True)
class ControllerDecision:
    """A controller's explainable request for the next green phase."""

    inputs: Mapping[Approach, ApproachDemand]
    phase_scores: Mapping[Phase, float]
    rule_fired: str
    green_seconds: int
    reason: str
    requested_phase: Phase


@dataclass(frozen=True)
class SafetyTimings:
    """Clearance durations shared by the signal policies."""

    yellow_seconds: int = 3
    all_red_seconds: int = 1

    def __post_init__(self) -> None:
        if self.yellow_seconds < 1 or self.all_red_seconds < 1:
            raise ValueError("Yellow and all-red durations must be at least one second.")


@dataclass
class SignalState:
    """Current displayed phase and any phase waiting for safe clearance."""

    phase: Phase
    stage: Stage = "green"
    elapsed_seconds: int = 0
    pending_phase: Phase | None = None


class SignalController(ABC):
    """Interface implemented by fixed-time and adaptive policies."""

    @abstractmethod
    def decide(
        self,
        inputs: DemandInputs,
        current_phase: Phase,
        elapsed_green_seconds: int,
        emergency_approach: Approach | None = None,
    ) -> ControllerDecision:
        """Return the next requested green and an explanation."""


class SignalSafetyMachine:
    """Apply yellow and all-red before accepting any different green phase."""

    def __init__(
        self,
        timings: SafetyTimings = SafetyTimings(),
        initial_phase: Phase = "north_south",
    ) -> None:
        self.timings = timings
        self.state = SignalState(phase=initial_phase)

    def request_phase(self, phase: Phase) -> SignalState:
        """Request a phase, always using the configured clearance sequence."""
        state = self.state
        if state.stage == "green":
            if phase != state.phase:
                state.pending_phase = phase
                state.stage = "yellow"
                state.elapsed_seconds = 0
        else:
            state.pending_phase = phase
        return state

    def step(self, seconds: int = 1) -> SignalState:
        """Advance the signal clock, including transitions at exact boundaries."""
        if seconds < 1:
            raise ValueError("seconds must be at least one.")

        remaining = seconds
        while remaining:
            state = self.state
            if state.stage == "green":
                state.elapsed_seconds += remaining
                break

            duration = (
                self.timings.yellow_seconds
                if state.stage == "yellow"
                else self.timings.all_red_seconds
            )
            until_transition = duration - state.elapsed_seconds
            elapsed = min(remaining, until_transition)
            state.elapsed_seconds += elapsed
            remaining -= elapsed
            if state.elapsed_seconds < duration:
                break

            state.elapsed_seconds = 0
            if state.stage == "yellow":
                state.stage = "all_red"
            else:
                if state.pending_phase is None:
                    raise RuntimeError("All-red clearance ended without a pending phase.")
                state.phase = state.pending_phase
                state.pending_phase = None
                state.stage = "green"
        return self.state
