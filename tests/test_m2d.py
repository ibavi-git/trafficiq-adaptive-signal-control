import xml.etree.ElementTree as ET

from controllers.base import ApproachDemand, SafetyTimings
from controllers.max_pressure import MaxPressureController
from simulation.demand_generator import (
    BALANCED_PEAK_RATES,
    generate_preset,
    whole_run_average_rates,
)


def test_shifting_and_pulse_profiles_are_deterministic_and_balanced(tmp_path):
    for preset in ("shifting", "pulse"):
        first = generate_preset(
            preset, tmp_path / preset / "first.rou.xml", 900, seed=7
        )
        second = generate_preset(
            preset, tmp_path / preset / "second.rou.xml", 900, seed=7
        )
        assert first.read_bytes() == second.read_bytes()
        assert sum(whole_run_average_rates(preset, 900).values()) == sum(
            BALANCED_PEAK_RATES.values()
        )

    shifting = ET.parse(tmp_path / "shifting" / "first.rou.xml").getroot()
    early = [vehicle for vehicle in shifting.findall("vehicle") if float(vehicle.get("depart")) < 450]
    late = [vehicle for vehicle in shifting.findall("vehicle") if float(vehicle.get("depart")) >= 450]
    assert sum(vehicle.get("route") in {"route_north", "route_south"} for vehicle in early) > sum(
        vehicle.get("route") in {"route_east", "route_west"} for vehicle in early
    )
    assert sum(vehicle.get("route") in {"route_east", "route_west"} for vehicle in late) > sum(
        vehicle.get("route") in {"route_north", "route_south"} for vehicle in late
    )

    pulse = ET.parse(tmp_path / "pulse" / "first.rou.xml").getroot()
    for start, allowed_routes in (
        (0, {"route_north", "route_south"}),
        (60, {"route_east", "route_west"}),
        (120, {"route_north", "route_south"}),
    ):
        routes = {
            vehicle.get("route")
            for vehicle in pulse.findall("vehicle")
            if start <= float(vehicle.get("depart")) < start + 60
        }
        assert routes
        assert routes <= allowed_routes


def test_max_pressure_uses_margin_minimum_maximum_and_shared_clearance():
    timings = SafetyTimings(yellow_seconds=3, all_red_seconds=1)
    controller = MaxPressureController(
        min_green_seconds=10,
        max_green_seconds=20,
        switch_margin=3,
        timings=timings,
    )
    demand = {
        "north": ApproachDemand(queue=1),
        "east": ApproachDemand(queue=10),
    }

    before_minimum = controller.decide(demand, "north_south", 5)
    above_margin = controller.decide(demand, "north_south", 10)
    at_maximum = controller.decide({}, "north_south", 20)

    assert controller.timings == timings
    assert before_minimum.rule_fired == "min-green-hold"
    assert before_minimum.requested_phase == "north_south"
    assert above_margin.rule_fired == "higher-pressure"
    assert above_margin.requested_phase == "east_west"
    assert above_margin.phase_scores == {"north_south": 1, "east_west": 10}
    assert "margin" in above_margin.reason
    assert above_margin.green_seconds == 10
    assert at_maximum.rule_fired == "max-green-switch"
    assert at_maximum.requested_phase == "east_west"
