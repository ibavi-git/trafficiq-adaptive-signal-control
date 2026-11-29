"""Parse trip and queue outputs into comparable traffic metrics."""

from __future__ import annotations

import math
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path

APPROACH_LANE_PREFIXES = {
    "north": "N_in_",
    "south": "S_in_",
    "east": "E_in_",
    "west": "W_in_",
}


@dataclass(frozen=True)
class SumoMetrics:
    """Run-level trip measures and per-approach queue lengths in meters."""

    average_wait_seconds: float
    average_time_loss_seconds: float
    p95_wait_seconds: float
    average_queue_meters: dict[str, float]
    peak_queue_meters: dict[str, float]
    throughput: int


def parse_sumo_metrics(
    tripinfo_file: str | Path,
    queue_file: str | Path,
) -> SumoMetrics:
    """Read completed trip metrics and time-averaged per-approach lane queues."""
    trips = ET.parse(tripinfo_file).getroot().findall("tripinfo")
    waits = [_number(trip, "waitingTime") for trip in trips]
    time_losses = [_number(trip, "timeLoss") for trip in trips]

    queue_totals = {approach: 0.0 for approach in APPROACH_LANE_PREFIXES}
    peak_queues = {approach: 0.0 for approach in APPROACH_LANE_PREFIXES}
    queue_timesteps = 0
    for _, timestep in ET.iterparse(queue_file, events=("end",)):
        if timestep.tag != "data":
            continue
        queue_timesteps += 1
        current_queues = {approach: 0.0 for approach in APPROACH_LANE_PREFIXES}
        for lane in timestep.findall("./lanes/lane"):
            lane_id = lane.get("id", "")
            approach = next(
                (
                    name
                    for name, prefix in APPROACH_LANE_PREFIXES.items()
                    if lane_id.startswith(prefix)
                ),
                None,
            )
            if approach is not None:
                current_queues[approach] += _number(lane, "queueing_length")
        for approach, queue_length in current_queues.items():
            queue_totals[approach] += queue_length
            peak_queues[approach] = max(peak_queues[approach], queue_length)
        timestep.clear()

    if not trips:
        raise ValueError(f"No completed trips found in {tripinfo_file}.")
    if not queue_timesteps:
        raise ValueError(f"No queue timesteps found in {queue_file}.")

    return SumoMetrics(
        average_wait_seconds=math.fsum(waits) / len(waits),
        average_time_loss_seconds=math.fsum(time_losses) / len(time_losses),
        p95_wait_seconds=_percentile(waits, 95),
        average_queue_meters={
            approach: queue_totals[approach] / queue_timesteps
            for approach in APPROACH_LANE_PREFIXES
        },
        peak_queue_meters=peak_queues,
        throughput=len(trips),
    )


def _number(element: ET.Element, attribute: str) -> float:
    value = element.get(attribute)
    if value is None:
        raise ValueError(f"Missing {attribute!r} in <{element.tag}>.")
    number = float(value)
    if not math.isfinite(number) or number < 0:
        raise ValueError(f"Invalid {attribute!r} value: {value!r}.")
    return number


def _percentile(values: list[float], percentile: float) -> float:
    ordered = sorted(values)
    position = (len(ordered) - 1) * percentile / 100
    lower = math.floor(position)
    upper = math.ceil(position)
    fraction = position - lower
    return ordered[lower] * (1 - fraction) + ordered[upper] * fraction
