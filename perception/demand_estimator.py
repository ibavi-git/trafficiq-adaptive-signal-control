"""Convert approach entry counts into a demand-generator-compatible preset."""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Mapping

# Turning split is not measured in the sample clip.
# These assumptions are configuration inputs, not detections:
STRAIGHT_FRACTION = 0.70
LEFT_FRACTION = 0.15
RIGHT_FRACTION = 0.15


def counts_to_veh_per_hour(
    counts: Mapping[str, int | float],
    observation_seconds: float,
) -> dict[str, float]:
    """Scale approach entries to hourly arrival rates."""
    if not math.isfinite(observation_seconds) or observation_seconds <= 0:
        raise ValueError("observation_seconds must be finite and greater than zero.")
    for approach, count in counts.items():
        if not math.isfinite(float(count)) or float(count) < 0:
            raise ValueError(f"{approach} count must be finite and nonnegative.")
    return {
        approach: float(count) * 3600.0 / observation_seconds
        for approach, count in counts.items()
    }


def arrival_counts_to_veh_per_hour(
    counter_results: Mapping[str, Mapping[str, object]],
    observation_seconds: float,
) -> dict[str, float]:
    """Convert only the counter's accepted-arrival totals to hourly rates."""
    counts: dict[str, int] = {}
    for approach in ("north", "south", "east", "west"):
        try:
            arrivals = counter_results[approach]["arrivals"]
            total = arrivals["total"]
        except (KeyError, TypeError) as exc:
            raise ValueError(
                f"Counter results are missing {approach} arrival totals."
            ) from exc
        if isinstance(total, bool) or not isinstance(total, (int, float)):
            raise ValueError(f"{approach} arrival total must be numeric.")
        counts[approach] = total
    return counts_to_veh_per_hour(counts, observation_seconds)


def write_demand_preset(
    rates: Mapping[str, float],
    output_file: str | Path,
    preset_name: str = "video_clip",
) -> Path:
    """Write approach rates in the shape accepted by demand_generator."""
    if set(rates) != {"north", "south", "east", "west"}:
        raise ValueError("Rates must contain north, south, east, and west.")
    for approach, rate in rates.items():
        if not math.isfinite(rate) or rate < 0:
            raise ValueError(f"{approach} rate must be finite and nonnegative.")

    output_path = Path(output_file)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "name": preset_name,
        "rates": dict(rates),
        "turning_split": {
            "straight": STRAIGHT_FRACTION,
            "left": LEFT_FRACTION,
            "right": RIGHT_FRACTION,
        },
        "turning_split_measured": False,
    }
    output_path.write_text(
        json.dumps(payload, indent=2, sort_keys=True),
        encoding="utf-8",
    )
    return output_path


def write_arrival_demand_preset(
    counter_results: Mapping[str, Mapping[str, object]],
    observation_seconds: float,
    output_file: str | Path,
) -> Path:
    """Write demand using accepted arrivals, excluding all other categories."""
    rates = arrival_counts_to_veh_per_hour(counter_results, observation_seconds)
    return write_demand_preset(rates, output_file)
