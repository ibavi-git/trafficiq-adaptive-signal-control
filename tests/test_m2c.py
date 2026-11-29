import csv

from evaluation.run_benchmark import FixedProportionalController
from controllers.adaptive_rules import AdaptiveRulesController
from controllers.base import ApproachDemand, SafetyTimings
from controllers.fixed_time import FixedTimeController
from simulation.demand_generator import generate_preset
from simulation.sumo_runner import run_closed_loop


def test_logged_green_commitments_equal_completed_sumo_green_lengths(tmp_path):
    timings = SafetyTimings(yellow_seconds=3, all_red_seconds=1)
    routes = generate_preset(
        "balanced_low", tmp_path / "demand.rou.xml", duration_seconds=120, seed=100
    )
    controllers = (
        FixedTimeController(green_seconds=20, timings=timings),
        FixedProportionalController("asymmetric", timings),
        AdaptiveRulesController(
            min_green_seconds=5,
            max_green_seconds=20,
            starvation_guard_seconds=60,
            switch_margin=15,
            timings=timings,
        ),
    )

    for index, controller in enumerate(controllers):
        result = run_closed_loop(
            controller,
            routes,
            tmp_path / f"run_{index}",
            duration_seconds=120,
            seed=100,
        )
        green_seconds = 0
        committed_seconds = 0
        completed_segments = 0
        with result.decisions_file.open(newline="", encoding="utf-8") as log_file:
            for row in csv.DictReader(log_file):
                if row["stage"] == "green":
                    green_seconds += 1
                    if row["green_seconds"]:
                        committed_seconds += int(row["green_seconds"])
                        assert f"Commit this green for {row['green_seconds']} seconds" in row["reason"]
                if row["completed_green_seconds"]:
                    assert row["stage"] == "yellow"
                    assert int(row["completed_green_seconds"]) == green_seconds
                    assert committed_seconds == green_seconds
                    completed_segments += 1
                    green_seconds = 0
                    committed_seconds = 0

        assert completed_segments > 0


def test_adaptive_switch_margin_prevents_small_score_fluctuations():
    demand = {"north": ApproachDemand(queue=5)}
    controller = AdaptiveRulesController(
        min_green_seconds=1,
        max_green_seconds=30,
        starvation_guard_seconds=60,
        switch_margin=20,
    )

    decision = controller.decide(
        demand,
        current_phase="east_west",
        elapsed_green_seconds=5,
    )

    assert decision.requested_phase == "east_west"
    assert decision.rule_fired == "switch-margin-hold"
    assert "switch margin" in decision.reason
