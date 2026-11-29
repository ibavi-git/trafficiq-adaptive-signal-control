"""Generate deterministic, seeded SUMO demand files for the four approaches."""

from __future__ import annotations

import math
import random
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Mapping

from signal.base import APPROACHES

DemandPreset = dict[str, float]

PRESETS: dict[str, DemandPreset] = {
    "balanced_low": {approach: 300.0 for approach in APPROACHES},
    "balanced_peak": {approach: 1200.0 for approach in APPROACHES},
    "asymmetric": {
        "north": 1800.0,
        "south": 1800.0,
        "east": 600.0,
        "west": 600.0,
    },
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

    rng = random.Random(seed)
    vehicles: list[tuple[float, str, str]] = []
    for approach in APPROACHES:
        rate_per_second = rates[approach] / 3600.0
        if rate_per_second == 0:
            continue
        departure = rng.expovariate(rate_per_second)
        index = 0
        while departure < duration_seconds:
            vehicles.append((departure, approach, f"{approach}_{index:06d}"))
            departure += rng.expovariate(rate_per_second)
            index += 1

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
) -> Path:
    """Generate one of the documented traffic-demand presets."""
    try:
        rates = PRESETS[name]
    except KeyError as exc:
        raise ValueError(f"Unknown demand preset {name!r}; choose from {sorted(PRESETS)}.") from exc
    return generate_demand(output_file, rates, duration_seconds, seed)
