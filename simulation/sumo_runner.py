"""Run SUMO headlessly with live signal-controller decisions through TraCI."""

from __future__ import annotations

import csv
import json
import shutil
import statistics
from dataclasses import asdict, dataclass
from pathlib import Path
import xml.etree.ElementTree as ET

import traci

from controllers.base import (
    APPROACHES,
    PHASES,
    PHASE_APPROACHES,
    ApproachDemand,
    ControllerDecision,
    DemandInputs,
    Phase,
    SafetyTimings,
    SignalController,
    SignalSafetyMachine,
)

PROJECT_ROOT = Path(__file__).resolve().parents[1]
NETWORK_FILE = PROJECT_ROOT / "simulation" / "nets" / "intersection.net.xml"
TRAFFIC_LIGHT_ID = "C"

GREEN_STATES: dict[Phase, str] = {
    "north_south": "GGGgrrrrGGGgrrrr",
    "east_west": "rrrrGGGgrrrrGGGg",
}
YELLOW_STATES: dict[Phase, str] = {
    "north_south": "yyyyrrrryyyyrrrr",
    "east_west": "rrrryyyyrrrryyyy",
}
ALL_RED_STATE = "r" * 16


@dataclass(frozen=True)
class SimulationResult:
    """Paths and stable summary counts for a completed SUMO run."""

    tripinfo_file: Path
    summary_file: Path
    queue_file: Path
    decisions_file: Path
    steps: int
    departed: int
    arrived: int
    still_in_network: int
    pending: int
    mean_insertion_delay_seconds: float


def run_closed_loop(
    controller: SignalController,
    route_file: str | Path,
    output_dir: str | Path,
    duration_seconds: int = 120,
    seed: int = 42,
) -> SimulationResult:
    """Execute a SUMO run, using the policy and shared clearance state machine."""
    sumo = shutil.which("sumo")
    if sumo is None:
        raise RuntimeError("SUMO was not found on PATH; install SUMO and configure PATH.")
    if duration_seconds < 1:
        raise ValueError("duration_seconds must be at least one.")
    route_path = Path(route_file).resolve(strict=True)
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)
    tripinfo_file = output_path / "tripinfo.xml"
    summary_file = output_path / "summary.xml"
    queue_file = output_path / "queue.xml"
    decisions_file = output_path / "decisions.csv"

    timings = getattr(controller, "timings", None)
    if not isinstance(timings, SafetyTimings):
        raise TypeError("Controller must expose shared SafetyTimings as .timings.")
    safety = SignalSafetyMachine(timings=timings)
    command = [
        sumo,
        "--net-file",
        str(NETWORK_FILE),
        "--route-files",
        str(route_path),
        "--tripinfo-output",
        str(tripinfo_file.resolve()),
        "--summary-output",
        str(summary_file.resolve()),
        "--summary-output.period",
        "1",
        "--queue-output",
        str(queue_file.resolve()),
        "--queue-output.period",
        "1",
        "--seed",
        str(seed),
        "--step-length",
        "1",
        "--end",
        str(duration_seconds),
        "--no-step-log",
        "true",
        "--duration-log.disable",
        "true",
    ]

    traci.start(command)
    departed = 0
    arrived = 0
    step_count = 0
    insertion_delays: list[float] = []
    committed_green_deadline: int | None = None
    active_decision: ControllerDecision | None = None
    try:
        traffic_lights = traci.trafficlight.getIDList()
        if TRAFFIC_LIGHT_ID not in traffic_lights:
            raise RuntimeError(f"SUMO network is missing traffic light {TRAFFIC_LIGHT_ID!r}.")
        lane_count = {
            approach: traci.edge.getLaneNumber(f"{approach[0].upper()}_in")
            for approach in APPROACHES
        }
        with decisions_file.open("w", newline="", encoding="utf-8") as csv_file:
            writer = csv.DictWriter(csv_file, fieldnames=_CSV_FIELDS, lineterminator="\n")
            writer.writeheader()
            while traci.simulation.getTime() < duration_seconds:
                inputs = _read_inputs(lane_count)
                state = safety.state
                commitment_start = False
                completed_green_seconds: int | None = None
                if state.stage == "green" and (
                    active_decision is None
                    or committed_green_deadline is None
                    or state.elapsed_seconds >= committed_green_deadline
                ):
                    decision = controller.decide(
                        inputs=inputs,
                        current_phase=state.phase,
                        elapsed_green_seconds=state.elapsed_seconds,
                    )
                    if decision.requested_phase != state.phase:
                        completed_green_seconds = state.elapsed_seconds
                        safety.request_phase(decision.requested_phase)
                        committed_green_deadline = None
                    else:
                        committed_green_deadline = (
                            state.elapsed_seconds + decision.green_seconds
                        )
                        commitment_start = True
                    active_decision = decision
                if active_decision is None:
                    raise RuntimeError("Signal controller has no active decision to log.")
                decision = active_decision
                state = safety.state

                signal_state = _signal_state(state.stage, state.phase)
                # This switches SUMO's static program to TraCI's online control.
                traci.trafficlight.setRedYellowGreenState(
                    TRAFFIC_LIGHT_ID, signal_state
                )
                if (
                    traci.trafficlight.getRedYellowGreenState(TRAFFIC_LIGHT_ID)
                    != signal_state
                ):
                    raise RuntimeError("SUMO did not apply the controller's signal state.")
                writer.writerow(
                    _decision_row(
                        traci.simulation.getTime(),
                        state.stage,
                        state.phase,
                        state.pending_phase,
                        signal_state,
                        inputs,
                        decision,
                        (
                            decision.green_seconds
                            if commitment_start
                            else None
                        ),
                        state.elapsed_seconds,
                        completed_green_seconds,
                        (
                            max(0, committed_green_deadline - state.elapsed_seconds)
                            if state.stage == "green"
                            and committed_green_deadline is not None
                            else 0
                        ),
                    )
                )
                traci.simulationStep()
                if (
                    traci.trafficlight.getRedYellowGreenState(TRAFFIC_LIGHT_ID)
                    != signal_state
                ):
                    raise RuntimeError("SUMO signal program overrode the controller.")
                safety.step()
                departed_ids = traci.simulation.getDepartedIDList()
                departed += len(departed_ids)
                insertion_delays.extend(
                    traci.vehicle.getDepartDelay(vehicle_id)
                    for vehicle_id in departed_ids
                )
                arrived += len(traci.simulation.getArrivedIDList())
                step_count += 1
        still_in_network = traci.vehicle.getIDCount()
        pending = len(traci.simulation.getPendingVehicles())
    finally:
        traci.close()

    return SimulationResult(
        tripinfo_file=tripinfo_file,
        summary_file=summary_file,
        queue_file=queue_file,
        decisions_file=decisions_file,
        steps=step_count,
        departed=departed,
        arrived=arrived,
        still_in_network=still_in_network,
        pending=pending,
        mean_insertion_delay_seconds=(
            statistics.fmean(insertion_delays) if insertion_delays else 0.0
        ),
    )


def _read_inputs(lane_counts: dict[str, int]) -> DemandInputs:
    inputs: dict[str, ApproachDemand] = {}
    for approach in APPROACHES:
        edge_id = f"{approach[0].upper()}_in"
        vehicle_ids = traci.edge.getLastStepVehicleIDs(edge_id)
        queue = sum(
            traci.lane.getLastStepHaltingNumber(f"{edge_id}_{lane_index}")
            for lane_index in range(lane_counts[approach])
        )
        waiting = max(
            (traci.vehicle.getAccumulatedWaitingTime(vehicle_id) for vehicle_id in vehicle_ids),
            default=0.0,
        )
        inputs[approach] = ApproachDemand(
            queue=float(queue),
            count=float(len(vehicle_ids)),
            wait=float(waiting),
        )
    return inputs


def _signal_state(stage: str, phase: Phase) -> str:
    if stage == "yellow":
        return YELLOW_STATES[phase]
    if stage == "all_red":
        return ALL_RED_STATE
    if stage == "green":
        return GREEN_STATES[phase]
    raise ValueError(f"Unknown signal stage: {stage!r}")


def _decision_row(
    time_seconds: float,
    stage: str,
    phase: Phase,
    pending_phase: Phase | None,
    signal_state: str,
    inputs: DemandInputs,
    decision: ControllerDecision,
    green_seconds: int | None,
    green_elapsed_seconds: int,
    completed_green_seconds: int | None,
    green_seconds_remaining: int,
) -> dict[str, object]:
    reason = decision.reason
    if stage == "green":
        if green_seconds is None:
            reason = (
                f"Committed green continues; {green_seconds_remaining} seconds "
                f"remain in the {decision.green_seconds}-second interval. "
                f"{reason}"
            )
        else:
            reason = (
                f"Commit this green for {green_seconds} seconds, then re-evaluate. "
                f"{reason}"
            )
    elif stage == "yellow":
        reason = (
            f"Green ended after {completed_green_seconds} seconds; "
            f"yellow clearance is active. {reason}"
        )
    else:
        reason = f"All-red clearance is active. {reason}"
    return {
        "time_seconds": f"{time_seconds:.1f}",
        "stage": stage,
        "phase": phase,
        "pending_phase": pending_phase or "",
        "signal_state": signal_state,
        "inputs": json.dumps(
            {approach: asdict(inputs[approach]) for approach in APPROACHES},
            sort_keys=True,
            separators=(",", ":"),
        ),
        "phase_scores": json.dumps(
            {phase_name: decision.phase_scores[phase_name] for phase_name in PHASES},
            sort_keys=True,
            separators=(",", ":"),
        ),
        "rule_fired": decision.rule_fired,
        "green_seconds": green_seconds if green_seconds is not None else "",
        "green_elapsed_seconds": green_elapsed_seconds,
        "completed_green_seconds": (
            completed_green_seconds if completed_green_seconds is not None else ""
        ),
        "green_seconds_remaining": green_seconds_remaining,
        "requested_phase": decision.requested_phase,
        "reason": reason,
    }


_CSV_FIELDS = (
    "time_seconds",
    "stage",
    "phase",
    "pending_phase",
    "signal_state",
    "inputs",
    "phase_scores",
    "rule_fired",
    "green_seconds",
    "green_elapsed_seconds",
    "completed_green_seconds",
    "green_seconds_remaining",
    "requested_phase",
    "reason",
)
