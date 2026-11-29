import json

from perception.approach_counter import (
    count_tracks,
    load_polygons,
)
from perception.demand_estimator import (
    arrival_counts_to_veh_per_hour,
    counts_to_veh_per_hour,
    write_demand_preset,
)
from simulation.demand_generator import generate_preset, whole_run_average_rates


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


def _polygons():
    return {
        "north": [(0, 0), (40, 0), (40, 40), (0, 40)],
        "south": [(60, 60), (100, 60), (100, 100), (60, 100)],
        "east": [(60, 0), (100, 0), (100, 40), (60, 40)],
        "west": [(0, 60), (40, 60), (40, 100), (0, 100)],
        "junction": [(45, 45), (55, 45), (55, 55), (45, 55)],
    }


def _track_frame(frame_number, *tracks):
    return {
        "frame": frame_number,
        "tracks": [
            {
                "track_id": track_id,
                "bbox": [x - 5, y - 5, x + 5, y + 5],
            }
            for track_id, x, y in tracks
        ],
    }


def test_inbound_filtering_excludes_outbound_flicker_and_initial_queue():
    frames = [
        _track_frame(0, (90, 10, 30)),
        _track_frame(1, (90, 10, 30), (1, 35, 5)),
        _track_frame(2, (90, 10, 30)),
        _track_frame(3, (90, 10, 30)),
        _track_frame(4, (2, 35, 35), (3, 5, 5)),
        _track_frame(5, (2, 5, 5), (3, 10, 10)),
        _track_frame(6, (2, 4, 4), (3, 20, 20)),
        _track_frame(61, (4, 90, 10)),
        _track_frame(62, (4, 90, 12)),
        _track_frame(63, (4, 90, 14)),
    ]

    result = count_tracks(frames, _polygons(), fps=1)
    north = result["north"]

    assert north["arrivals"]["total"] == 1
    assert north["initial_queue"]["total"] == 1
    assert north["excluded_short"]["total"] == 1
    assert north["excluded_away"]["total"] == 1
    assert result["east"]["arrivals"]["bins"] == {1: 1}


def test_still_track_counts_only_after_one_second():
    frames = [
        _track_frame(0),
        _track_frame(1, (10, 10, 10)),
        _track_frame(2, (10, 10, 10)),
        _track_frame(3, (10, 10, 10)),
    ]

    result = count_tracks(frames, _polygons(), fps=2)

    assert result["north"]["arrivals"]["total"] == 1
    assert result["north"]["arrivals"]["bins"] == {0: 1}


def test_id_switch_grace_merges_only_nearby_track():
    frames = [
        _track_frame(0),
        _track_frame(1, (1, 5, 5)),
        _track_frame(2, (1, 10, 10)),
        _track_frame(3, (1, 16, 16), (3, 35, 35)),
        _track_frame(4),
        _track_frame(5, (2, 17, 17), (3, 34, 34)),
        _track_frame(6, (2, 20, 20), (3, 33, 33)),
    ]

    result = count_tracks(
        frames,
        _polygons(),
        fps=1,
        grace_frames=3,
        grace_distance_multiplier=1.5,
    )

    assert result["north"]["arrivals"]["total"] == 2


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


def test_arrival_rates_exclude_non_arrival_counter_categories():
    results = {
        approach: {
            "arrivals": {"total": count},
            "initial_queue": {"total": 100},
            "excluded_short": {"total": 100},
            "excluded_away": {"total": 100},
        }
        for approach, count in zip(
            ("north", "south", "east", "west"),
            (30, 20, 15, 15),
        )
    }

    assert arrival_counts_to_veh_per_hour(results, 600) == {
        "north": 180,
        "south": 120,
        "east": 90,
        "west": 90,
    }


def test_video_clip_preset_uses_data_rates(tmp_path):
    rates_file = tmp_path / "video_demand.json"
    rates_file.write_text(
        json.dumps(
            {
                "rates": {
                    "north": 180,
                    "south": 120,
                    "east": 90,
                    "west": 90,
                }
            }
        ),
        encoding="utf-8",
    )
    first = generate_preset(
        "video_clip",
        tmp_path / "first.rou.xml",
        duration_seconds=60,
        seed=7,
        video_demand_file=rates_file,
    )
    second = generate_preset(
        "video_clip",
        tmp_path / "second.rou.xml",
        duration_seconds=60,
        seed=7,
        video_demand_file=rates_file,
    )

    assert first.read_bytes() == second.read_bytes()
    assert whole_run_average_rates(
        "video_clip", video_demand_file=rates_file
    ) == {"north": 180, "south": 120, "east": 90, "west": 90}
