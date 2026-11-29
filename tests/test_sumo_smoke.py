import shutil
from pathlib import Path

import pytest
import traci


PROJECT_ROOT = Path(__file__).resolve().parents[1]
CONFIG = PROJECT_ROOT / "simulation" / "nets" / "hello_sumo.sumocfg"


def test_sumo_vehicles_stop_at_red_and_clear():
    sumo = shutil.which("sumo")
    if sumo is None:
        pytest.fail("SUMO was not found on PATH; install SUMO and configure PATH.")

    traci.start(
        [
            sumo,
            "-c",
            str(CONFIG),
            "--no-step-log",
            "true",
            "--duration-log.disable",
            "true",
        ]
    )
    departed = 0
    arrived = 0
    stopped_at_red = set()

    try:
        while traci.simulation.getTime() < 60:
            traci.simulationStep()
            departed += len(traci.simulation.getDepartedIDList())
            arrived += len(traci.simulation.getArrivedIDList())

            for vehicle_id in traci.vehicle.getIDList():
                tls_info = traci.vehicle.getNextTLS(vehicle_id)
                if not tls_info:
                    continue
                _, _, distance, signal_state = tls_info[0]
                if (
                    signal_state.lower() == "r"
                    and 0 <= distance < 20
                    and traci.vehicle.getSpeed(vehicle_id) < 0.1
                ):
                    stopped_at_red.add(vehicle_id)
    finally:
        traci.close()

    assert departed > 0, "No vehicles entered the simulation."
    assert stopped_at_red, "No vehicle was observed stopped at a red signal."
    assert arrived > 0, "No vehicles cleared the intersection."
