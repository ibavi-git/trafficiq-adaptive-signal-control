import csv
import xml.etree.ElementTree as ET

import pytest

from controllers.adaptive_rules import AdaptiveRulesController
from controllers.base import SafetyTimings
from controllers.fixed_time import FixedTimeController
from simulation.demand_generator import PRESETS, generate_preset
from simulation.sumo_runner import run_closed_loop


@pytest.mark.parametrize(
    "controller_factory",
    [
        pytest.param(FixedTimeController, id="fixed-time"),
        pytest.param(AdaptiveRulesController, id="adaptive"),
    ],
)
def test_closed_loop_is_safe_and_deterministic(tmp_path, controller_factory):
    timings = SafetyTimings(yellow_seconds=3, all_red_seconds=1)
    first_routes = generate_preset(
        "balanced_low", tmp_path / "first" / "demand.rou.xml", 120, seed=42
    )
    second_routes = generate_preset(
        "balanced_low", tmp_path / "second" / "demand.rou.xml", 120, seed=42
    )
    assert first_routes.read_bytes() == second_routes.read_bytes()

    first = run_closed_loop(
        controller_factory(timings=timings),
        first_routes,
        tmp_path / "first",
        duration_seconds=120,
        seed=42,
    )
    second = run_closed_loop(
        controller_factory(timings=timings),
        second_routes,
        tmp_path / "second",
        duration_seconds=120,
        seed=42,
    )

    assert first.steps == second.steps == 120
    assert first.departed > 0
    assert first.departed == second.departed
    assert first.arrived == second.arrived
    assert _trip_records(first.tripinfo_file) == _trip_records(second.tripinfo_file)
    assert first.summary_file.is_file()
    assert first.queue_file.is_file()
    assert first.decisions_file.read_bytes() == second.decisions_file.read_bytes()
    assert first.tripinfo_file.is_file()

    with first.decisions_file.open(newline="", encoding="utf-8") as log_file:
        rows = list(csv.DictReader(log_file))
    assert len(rows) == 120
    assert all(row["reason"] for row in rows)

    previous_green = None
    clearance_seen = False
    for row in rows:
        if row["stage"] != "green":
            clearance_seen = True
            continue
        if previous_green is not None and row["phase"] != previous_green:
            assert clearance_seen, "A green phase changed without yellow/all-red."
        previous_green = row["phase"]
        clearance_seen = False


def test_all_demand_presets_are_defined_with_north_south_three_times_east_west():
    assert set(PRESETS) == {"balanced_low", "balanced_peak", "asymmetric"}
    asymmetric = PRESETS["asymmetric"]
    assert asymmetric["north"] == 3 * asymmetric["east"]
    assert asymmetric["south"] == 3 * asymmetric["west"]


def _trip_records(path):
    root = ET.parse(path).getroot()
    return [ET.tostring(record) for record in root.findall("tripinfo")]
