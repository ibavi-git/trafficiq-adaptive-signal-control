"""Generate deterministic, seeded SUMO demand files for the four approaches."""

from __future__ import annotations

import json
import math
import random
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Mapping, Sequence

from controllers.base import APPROACHES

DemandPreset = dict[str, float]
VIDEO_DEMAND_FILE = Path(__file__).resolve().parents[1] / "data" / "video_demand.json"

PRESETS: dict[str, DemandPreset] = {
    "balanced_low": {approach: 300.0 for approach in APPROACHES},
    "balanced_peak": {approach: 1200.0 for approach in APPROACHES},
    "asymmetric": {
        "north": 1800.0,
        "south": 1800.0,
        "east": 600.0,
        "west": 600.0,
    },
    "shifting": {approach: 1200.0 for approach in APPROACHES},
    "pulse": {approach: 1200.0 for approach in APPROACHES},
    "video_clip": {approach: 0.0 for approach in APPROACHES},
}

BALANCED_PEAK_RATES: DemandPreset = {
    approach: 1200.0 for approach in APPROACHES
}
SHIFT_NS_HEAVY: DemandPreset = {
    "north": 1800.0,
    "south": 1800.0,
    "east": 600.0,
    "west": 600.0,
}
SHIFT_EW_HEAVY: DemandPreset = {
    "north": 600.0,
    "south": 600.0,
    "east": 1800.0,
    "west": 1800.0,
}
PULSE_NS: DemandPreset = {
    "north": 2400.0,
    "south": 2400.0,
    "east": 0.0,
    "west": 0.0,
}
PULSE_EW: DemandPreset = {
    "north": 0.0,
    "south": 0.0,
    "east": 2400.0,
    "west": 2400.0,
}

ROUTES = {
    "north": ("N_in", "S_out"),
    "south": ("S_in", "N_out"),
    "east": ("E_in", "W_out"),
    "west": ("W_in", "E_out"),
}


def generate_demand(
    output_file: str | Path,
    vehs_per_hour: Mapping[str, float],
    duration_seconds: float,
    seed: int,
    rate_segments: Sequence[tuple[float, Mapping[str, float]]] | None = None,
) -> Path:
    """Write a seeded Poisson arrival schedule as explicit SUMO vehicles."""
    if not math.isfinite(duration_seconds) or duration_seconds <= 0:
        raise ValueError("duration_seconds must be finite and greater than zero.")
    if isinstance(seed, bool) or not isinstance(seed, int) or seed < 0:
        raise ValueError("seed must be a nonnegative integer.")
    unexpected = set(vehs_per_hour) - set(APPROACHES)
    if unexpected:
        raise ValueError(f"Unknown approaches: {sorted(unexpected)}")

    rates: dict[str, float] = {}
    for approach in APPROACHES:
        rate = float(vehs_per_hour.get(approach, 0.0))
        if not math.isfinite(rate) or rate < 0:
            raise ValueError(f"{approach} vehsPerHour must be finite and nonnegative.")
        rates[approach] = rate

    root = ET.Element("routes")
    ET.SubElement(
        root,
        "vType",
        {
            "id": "car",
            "accel": "2.6",
            "decel": "4.5",
            "length": "5",
            "maxSpeed": "13.89",
            "sigma": "0.5",
            "minGap": "2.5",
        },
    )
    for approach, (inbound, outbound) in ROUTES.items():
        ET.SubElement(
            root,
            "route",
            {"id": f"route_{approach}", "edges": f"{inbound} {outbound}"},
        )

    segments = rate_segments or ((duration_seconds, vehs_per_hour),)
    if not math.isclose(
        math.fsum(segment_duration for segment_duration, _ in segments),
        duration_seconds,
        rel_tol=0,
        abs_tol=1e-9,
    ):
        raise ValueError("Rate segment durations must sum to duration_seconds.")
    normalized_segments: list[tuple[float, dict[str, float]]] = []
    for segment_duration, segment_rates in segments:
        if not math.isfinite(segment_duration) or segment_duration <= 0:
            raise ValueError("Each rate segment duration must be finite and positive.")
        if set(segment_rates) - set(APPROACHES):
            raise ValueError("Rate segments contain an unknown approach.")
        normalized_rates: dict[str, float] = {}
        for approach in APPROACHES:
            rate = float(segment_rates.get(approach, 0.0))
            if not math.isfinite(rate) or rate < 0:
                raise ValueError("Segment vehsPerHour rates must be finite and nonnegative.")
            normalized_rates[approach] = rate
        normalized_segments.append((segment_duration, normalized_rates))

    rng = random.Random(seed)
    vehicles: list[tuple[float, str, str]] = []
    next_id = {approach: 0 for approach in APPROACHES}
    segment_start = 0.0
    for segment_duration, segment_rates in normalized_segments:
        segment_end = segment_start + segment_duration
        for approach in APPROACHES:
            rate_per_second = segment_rates[approach] / 3600.0
            if rate_per_second == 0:
                continue
            departure = segment_start + rng.expovariate(rate_per_second)
            while departure < segment_end:
                vehicle_id = f"{approach}_{next_id[approach]:06d}"
                vehicles.append((departure, approach, vehicle_id))
                next_id[approach] += 1
                departure += rng.expovariate(rate_per_second)
        segment_start = segment_end

    for departure, approach, vehicle_id in sorted(vehicles):
        ET.SubElement(
            root,
            "vehicle",
            {
                "id": vehicle_id,
                "type": "car",
                "route": f"route_{approach}",
                "depart": f"{departure:.3f}",
                "departLane": "best",
                "departSpeed": "max",
            },
        )

    ET.indent(root, space="    ")
    output_path = Path(output_file)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    ET.ElementTree(root).write(output_path, encoding="UTF-8", xml_declaration=True)
    with output_path.open("ab") as route_file:
        route_file.write(b"\n")
    return output_path


def generate_preset(
    name: str,
    output_file: str | Path,
    duration_seconds: float,
    seed: int,
    video_demand_file: str | Path = VIDEO_DEMAND_FILE,
) -> Path:
    """Generate one of the documented traffic-demand presets."""
    try:
        rates = PRESETS[name]
    except KeyError as exc:
        raise ValueError(f"Unknown demand preset {name!r}; choose from {sorted(PRESETS)}.") from exc
    if name == "video_clip":
        rates = _load_video_rates(video_demand_file)
        return generate_demand(output_file, rates, duration_seconds, seed)
    if name not in {"shifting", "pulse"}:
        return generate_demand(output_file, rates, duration_seconds, seed)

    if name == "shifting":
        segments = (
            (duration_seconds / 2, SHIFT_NS_HEAVY),
            (duration_seconds / 2, SHIFT_EW_HEAVY),
        )
    else:
        segments_list: list[tuple[float, Mapping[str, float]]] = []
        elapsed = 0.0
        pulse_index = 0
        while elapsed < duration_seconds:
            segment_duration = min(60.0, duration_seconds - elapsed)
            pulse_rates = PULSE_NS if pulse_index % 2 == 0 else PULSE_EW
            segments_list.append((segment_duration, pulse_rates))
            elapsed += segment_duration
            pulse_index += 1
        segments = tuple(segments_list)
    return generate_demand(
        output_file,
        rates,
        duration_seconds,
        seed,
        rate_segments=segments,
    )


def whole_run_average_rates(
    name: str,
    duration_seconds: float = 900,
    video_demand_file: str | Path = VIDEO_DEMAND_FILE,
) -> DemandPreset:
    """Return each regime's exact time-weighted per-approach hourly rate."""
    if name not in PRESETS:
        raise ValueError(f"Unknown demand preset {name!r}; choose from {sorted(PRESETS)}.")
    if not math.isfinite(duration_seconds) or duration_seconds <= 0:
        raise ValueError("duration_seconds must be finite and greater than zero.")
    if name == "shifting":
        return {
            approach: (SHIFT_NS_HEAVY[approach] + SHIFT_EW_HEAVY[approach]) / 2
            for approach in APPROACHES
        }
    if name == "pulse":
        ns_duration = math.fsum(
            min(60.0, duration_seconds - start)
            for start in range(0, math.ceil(duration_seconds), 120)
        )
        ns_duration = min(duration_seconds, ns_duration)
        ew_duration = duration_seconds - ns_duration
        return {
            "north": PULSE_NS["north"] * ns_duration / duration_seconds,
            "south": PULSE_NS["south"] * ns_duration / duration_seconds,
            "east": PULSE_EW["east"] * ew_duration / duration_seconds,
            "west": PULSE_EW["west"] * ew_duration / duration_seconds,
        }
    if name == "video_clip":
        return _load_video_rates(video_demand_file)
    return dict(PRESETS[name])


def _load_video_rates(path: str | Path) -> DemandPreset:
    """Read validated, measured approach arrival rates from the video preset."""
    with Path(path).open(encoding="utf-8") as demand_file:
        payload = json.load(demand_file)
    rates = payload.get("rates")
    if not isinstance(rates, dict) or set(rates) != set(APPROACHES):
        raise ValueError(
            "Video demand file must contain rates for north, south, east, and west."
        )
    normalized = {approach: float(rates[approach]) for approach in APPROACHES}
    for approach, rate in normalized.items():
        if not math.isfinite(rate) or rate < 0:
            raise ValueError(f"Video demand rate for {approach} must be finite and nonnegative.")
    return normalized
