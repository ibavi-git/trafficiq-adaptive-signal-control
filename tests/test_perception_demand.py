import json

from perception.approach_counter import (
    count_tracks,
    load_polygons,
)
from perception.demand_estimator import (
    counts_to_veh_per_hour,
    write_demand_preset,
)


def _frame(frame_number, track_id, x, y):
    return {
        "frame": frame_number,
        "tracks": [
            {
                "track_id": track_id,
                "bbox": [x - 5, y - 5, x + 5, y + 5],
                "class_name": "car",
            }
        ],
    }


def test_count_tracks_in_60_second_bins_and_uses_approach_polygons(tmp_path):
    polygons_file = tmp_path / "regions.json"
    polygons_file.write_text(
        json.dumps(
            {
                "north": [[0, 0], [20, 0], [20, 20], [0, 20]],
                "south": [[80, 80], [100, 80], [100, 100], [80, 100]],
                "east": [[80, 0], [100, 0], [100, 20], [80, 20]],
                "west": [[0, 80], [20, 80], [20, 100], [0, 100]],
            }
        ),
        encoding="utf-8",
    )
    polygons = load_polygons(polygons_file)
    frames = [
        _frame(0, 101, 10, 10),
        _frame(30, 101, 11, 11),
        _frame(60, 102, 10, 10),
        _frame(61, 103, 90, 90),
        _frame(62, 104, 90, 10),
        _frame(63, 105, 10, 90),
    ]

    bins = count_tracks(frames, polygons, fps=1, bin_seconds=60, grace_frames=5)

    assert bins["north"][0] == 1
    assert bins["north"][1] == 1
    assert bins["south"][1] == 1
    assert bins["east"][1] == 1
    assert bins["west"][1] == 1


def test_id_switch_grace_reuses_recent_track_in_same_approach():
    polygons = {
        "north": [(0, 0), (20, 0), (20, 20), (0, 20)],
        "south": [(80, 80), (100, 80), (100, 100), (80, 100)],
        "east": [(80, 0), (100, 0), (100, 20), (80, 20)],
        "west": [(0, 80), (20, 80), (20, 100), (0, 100)],
    }
    frames = [
        _frame(0, 7, 10, 10),
        _frame(5, 8, 11, 11),
        _frame(6, 9, 90, 90),
        _frame(11, 10, 11, 11),
    ]

    bins = count_tracks(frames, polygons, fps=1, bin_seconds=60, grace_frames=10)

    assert bins["north"][0] == 1
    assert bins["south"][0] == 1


def test_demand_rate_conversion_and_preset_shape(tmp_path):
    rates = counts_to_veh_per_hour(
        {"north": 30, "south": 20, "east": 15, "west": 15},
        observation_seconds=600,
    )

    assert rates == {
        "north": 180,
        "south": 120,
        "east": 90,
        "west": 90,
    }

    output = write_demand_preset(rates, tmp_path / "video_demand.json")
    payload = json.loads(output.read_text(encoding="utf-8"))
    assert payload["rates"] == rates
    assert payload["turning_split"] == {
        "straight": 0.70,
        "left": 0.15,
        "right": 0.15,
    }
    assert payload["turning_split_measured"] is False
