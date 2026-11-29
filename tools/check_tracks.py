# Inspect cached tracks and render a polygon/box overlay without running detection.

from __future__ import annotations

import json
import math
import sys
from dataclasses import dataclass, field
from pathlib import Path

import cv2
import numpy as np

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from perception.approach_counter import APPROACHES, load_polygons
from perception.detector import iter_cached_tracks

DATA_DIR = PROJECT_ROOT / "data"
APPROACH_LETTERS = {
    "north": "N",
    "south": "S",
    "east": "E",
    "west": "W",
}
COLORS = {
    "north": (0, 255, 0),
    "south": (0, 165, 255),
    "east": (255, 0, 0),
    "west": (255, 0, 255),
    "junction": (255, 255, 0),
}
POSSIBLE_SWITCH_DISTANCE_PX = 50.0
POSSIBLE_SWITCH_TIME_SECONDS = 1.0


@dataclass
class TrackSpan:
    track_id: int
    first_frame: int
    last_frame: int
    frames: int
    first_point: tuple[float, float]
    last_point: tuple[float, float]
    direction: str = "still"
    first_frame_flag: bool = False
    possible_switch_ids: set[int] = field(default_factory=set)


def main() -> None:
    video_path = DATA_DIR / "Intersection.mp4"
    cache_path = DATA_DIR / "tracks.json"
    polygons_path = DATA_DIR / "regions_clip1.json"
    output_path = DATA_DIR / "check_tracks.mp4"

    polygons = load_polygons(polygons_path)
    polygon_payload = json.loads(polygons_path.read_text(encoding="utf-8"))
    junction = [
        (float(point[0]), float(point[1]))
        for point in polygon_payload["polygons"]["junction"]
    ]
    junction_center = _polygon_center(junction)
    cached_frames = list(iter_cached_tracks(cache_path))
    if not cached_frames:
        raise ValueError(f"No track frames found in {cache_path}.")

    capture = cv2.VideoCapture(str(video_path))
    if not capture.isOpened():
        raise RuntimeError(f"Could not open source video: {video_path}")
    fps = float(capture.get(cv2.CAP_PROP_FPS))
    width = int(capture.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(capture.get(cv2.CAP_PROP_FRAME_HEIGHT))
    if not math.isfinite(fps) or fps <= 0 or width <= 0 or height <= 0:
        capture.release()
        raise RuntimeError("Source video has invalid frame rate or dimensions.")

    writer = cv2.VideoWriter(
        str(output_path),
        cv2.VideoWriter_fourcc(*"mp4v"),
        fps,
        (width, height),
    )
    if not writer.isOpened():
        capture.release()
        raise RuntimeError(f"Could not create diagnostic video: {output_path}")

    first_cache_frame = min(int(frame["frame"]) for frame in cached_frames)
    spans: dict[str, dict[int, TrackSpan]] = {
        approach: {} for approach in APPROACHES
    }
    try:
        frame_lookup = {int(frame["frame"]): frame for frame in cached_frames}
        frame_index = 0
        while True:
            success, image = capture.read()
            if not success:
                break

            frame_data = frame_lookup.get(frame_index, {"tracks": []})
            _draw_polygons(image, polygons, junction)
            for track in frame_data["tracks"]:
                track_id = int(track["track_id"])
                x1, y1, x2, y2 = (float(value) for value in track["bbox"])
                center = ((x1 + x2) / 2, (y1 + y2) / 2)
                approach = _approach_for_point(center, polygons)
                color = COLORS[approach] if approach else (220, 220, 220)
                cv2.rectangle(
                    image,
                    (round(x1), round(y1)),
                    (round(x2), round(y2)),
                    color,
                    2,
                )
                label = str(track_id)
                if approach is not None:
                    label += f" {APPROACH_LETTERS[approach]}"
                    _record_span(
                        spans[approach],
                        track_id,
                        frame_index,
                        center,
                        junction_center,
                        first_cache_frame,
                    )
                cv2.putText(
                    image,
                    label,
                    (round(x1), max(18, round(y1) - 5)),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.55,
                    color,
                    2,
                    cv2.LINE_AA,
                )

            timestamp = frame_index / fps
            cv2.putText(
                image,
                f"{timestamp:.2f} s",
                (20, 35),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.9,
                (255, 255, 255),
                2,
                cv2.LINE_AA,
            )
            writer.write(image)
            frame_index += 1
    finally:
        capture.release()
        writer.release()

    _find_possible_switches(spans, fps)
    _print_spans(spans, fps)
    print(f"\nAnnotated video: {output_path}")


def _record_span(
    approach_spans: dict[int, TrackSpan],
    track_id: int,
    frame: int,
    point: tuple[float, float],
    junction_center: tuple[float, float],
    first_cache_frame: int,
) -> None:
    span = approach_spans.get(track_id)
    if span is None:
        span = TrackSpan(
            track_id=track_id,
            first_frame=frame,
            last_frame=frame,
            frames=0,
            first_point=point,
            last_point=point,
            first_frame_flag=frame == first_cache_frame,
        )
        approach_spans[track_id] = span
    span.last_frame = frame
    span.last_point = point
    span.frames += 1
    first_distance = _distance(span.first_point, junction_center)
    last_distance = _distance(span.last_point, junction_center)
    if first_distance - last_distance > 15:
        span.direction = "toward"
    elif last_distance - first_distance > 15:
        span.direction = "away"
    else:
        span.direction = "still"


def _find_possible_switches(
    spans: dict[str, dict[int, TrackSpan]],
    fps: float,
) -> set[tuple[str, int, int]]:
    all_spans = [
        (approach, span)
        for approach, approach_spans in spans.items()
        for span in approach_spans.values()
    ]
    flagged: set[tuple[str, int, int]] = set()
    for old_approach, old_span in all_spans:
        for new_approach, new_span in all_spans:
            if old_span.track_id == new_span.track_id:
                continue
            gap_frames = new_span.first_frame - old_span.last_frame
            if gap_frames < 0 or gap_frames / fps > POSSIBLE_SWITCH_TIME_SECONDS:
                continue
            if _distance(old_span.last_point, new_span.first_point) > POSSIBLE_SWITCH_DISTANCE_PX:
                continue
            old_span.possible_switch_ids.add(new_span.track_id)
            new_span.possible_switch_ids.add(old_span.track_id)
            flagged.add((old_approach, old_span.track_id, new_span.track_id))
    return flagged


def _print_spans(
    spans: dict[str, dict[int, TrackSpan]],
    fps: float,
) -> None:
    for approach in APPROACHES:
        approach_spans = sorted(
            spans[approach].values(),
            key=lambda span: (span.first_frame, span.track_id),
        )
        print(f"\n{approach.upper()}: {len(approach_spans)} unique IDs")
        for span in approach_spans:
            flags = []
            if span.first_frame_flag:
                flags.append("PRESENT_IN_FIRST_FRAME")
            if span.possible_switch_ids:
                nearby = ",".join(
                    str(track_id) for track_id in sorted(span.possible_switch_ids)
                )
                flags.append(f"POSSIBLE_ID_SWITCH_WITH={nearby}")
            suffix = f" [{'; '.join(flags)}]" if flags else ""
            print(
                f"id={span.track_id} first={span.first_frame / fps:.2f}s "
                f"last={span.last_frame / fps:.2f}s frames={span.frames} "
                f"direction={span.direction}{suffix}"
            )


def _draw_polygons(
    image,
    polygons: dict[str, list[tuple[float, float]]],
    junction: list[tuple[float, float]],
) -> None:
    for approach, polygon in polygons.items():
        points = _cv_points(polygon)
        cv2.polylines(image, [points], True, COLORS[approach], 2)
        center = tuple(round(value) for value in _polygon_center(polygon))
        cv2.putText(
            image,
            APPROACH_LETTERS[approach],
            center,
            cv2.FONT_HERSHEY_SIMPLEX,
            1.0,
            COLORS[approach],
            2,
            cv2.LINE_AA,
        )
    cv2.polylines(image, [_cv_points(junction)], True, COLORS["junction"], 2)
    center = tuple(round(value) for value in _polygon_center(junction))
    cv2.putText(
        image,
        "J",
        center,
        cv2.FONT_HERSHEY_SIMPLEX,
        1.0,
        COLORS["junction"],
        2,
        cv2.LINE_AA,
    )


def _cv_points(points: list[tuple[float, float]]):
    return np.array(
        [[round(x), round(y)] for x, y in points],
        dtype="int32",
    )


def _approach_for_point(
    point: tuple[float, float],
    polygons: dict[str, list[tuple[float, float]]],
) -> str | None:
    x, y = point
    for approach in APPROACHES:
        if _inside_polygon(x, y, polygons[approach]):
            return approach
    return None


def _inside_polygon(
    x: float,
    y: float,
    polygon: list[tuple[float, float]],
) -> bool:
    inside = False
    for index, (x1, y1) in enumerate(polygon):
        x2, y2 = polygon[(index + 1) % len(polygon)]
        if (y1 > y) != (y2 > y):
            edge_x = x1 + (y - y1) * (x2 - x1) / (y2 - y1)
            if x < edge_x:
                inside = not inside
    return inside


def _polygon_center(points: list[tuple[float, float]]) -> tuple[float, float]:
    return (
        sum(point[0] for point in points) / len(points),
        sum(point[1] for point in points) / len(points),
    )


def _distance(
    first: tuple[float, float],
    second: tuple[float, float],
) -> float:
    return math.hypot(first[0] - second[0], first[1] - second[1])


if __name__ == "__main__":
    main()
