from controllers.adaptive_rules import AdaptiveRulesController
from controllers.base import (
    ApproachDemand,
    SafetyTimings,
    SignalSafetyMachine,
)
from controllers.fixed_time import FixedTimeController


def test_phase_change_never_jumps_directly_between_greens():
    machine = SignalSafetyMachine()

    machine.request_phase("east_west")
    assert machine.state.stage == "yellow"
    assert machine.state.phase == "north_south"

    machine.step(3)
    assert machine.state.stage == "all_red"
    assert machine.state.phase == "north_south"

    machine.step(1)
    assert machine.state.stage == "green"
    assert machine.state.phase == "east_west"


def test_yellow_and_all_red_durations_are_fully_honoured():
    machine = SignalSafetyMachine(SafetyTimings(yellow_seconds=3, all_red_seconds=1))
    machine.request_phase("east_west")

    machine.step(2)
    assert machine.state.stage == "yellow"
    machine.step(1)
    assert machine.state.stage == "all_red"
    machine.step(1)
    assert machine.state.stage == "green"


def test_adaptive_controller_respects_minimum_and_maximum_green():
    controller = AdaptiveRulesController(min_green_seconds=10, max_green_seconds=30)
    empty_inputs = {}

    early = controller.decide(empty_inputs, "north_south", elapsed_green_seconds=4)
    assert early.requested_phase == "north_south"
    assert early.rule_fired == "min-green-hold"
    assert early.green_seconds == 10

    high_demand = controller.decide(
        {"north": ApproachDemand(queue=10_000)},
        "north_south",
        elapsed_green_seconds=10,
    )
    assert high_demand.green_seconds == 30

    expired = controller.decide(empty_inputs, "north_south", elapsed_green_seconds=30)
    assert expired.requested_phase == "east_west"
    assert expired.rule_fired == "max-green-switch"
    assert expired.green_seconds == 10


def test_starvation_guard_eventually_serves_waiting_approach():
    controller = AdaptiveRulesController(
        min_green_seconds=5,
        max_green_seconds=30,
        starvation_guard_seconds=20,
    )
    decision = controller.decide(
        {"west": ApproachDemand(queue=1, count=2, wait=20)},
        "north_south",
        elapsed_green_seconds=5,
    )

    assert decision.requested_phase == "east_west"
    assert decision.rule_fired == "starvation-guard"
    assert decision.inputs["west"].wait == 20
    assert decision.phase_scores["east_west"] > decision.phase_scores["north_south"]
    assert decision.reason


def test_emergency_request_waits_for_yellow_and_all_red():
    controller = AdaptiveRulesController(min_green_seconds=10)
    decision = controller.decide(
        {},
        "north_south",
        elapsed_green_seconds=0,
        emergency_approach="west",
    )
    machine = SignalSafetyMachine()

    assert decision.rule_fired == "emergency-request"
    assert decision.requested_phase == "east_west"
    machine.request_phase(decision.requested_phase)
    assert machine.state.stage == "yellow"
    assert machine.state.phase == "north_south"

    machine.step(3)
    assert machine.state.stage == "all_red"
    assert machine.state.phase == "north_south"

    machine.step(1)
    assert machine.state.stage == "green"
    assert machine.state.phase == "east_west"


def test_fixed_and_adaptive_share_network_clearance_timings():
    network_timings = SafetyTimings(yellow_seconds=3, all_red_seconds=1)
    fixed = FixedTimeController(green_seconds=20, timings=network_timings)
    adaptive = AdaptiveRulesController(timings=network_timings)

    assert fixed.timings == adaptive.timings == network_timings


def test_fixed_time_controller_uses_twenty_second_network_green():
    fixed = FixedTimeController()

    before_expiry = fixed.decide({}, "north_south", elapsed_green_seconds=19)
    at_expiry = fixed.decide({}, "north_south", elapsed_green_seconds=20)

    assert before_expiry.requested_phase == "north_south"
    assert at_expiry.requested_phase == "east_west"
    assert before_expiry.green_seconds == at_expiry.green_seconds == 20
