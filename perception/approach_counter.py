"""Assign tracked vehicles to approach polygons and count 60-second demand."""

from __future__ import annotations

import json
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Mapping, Sequence

APPROACHES = ("north", "south", "east", "west")
COUNTER_CATEGORIES = ("arrivals", "initial_queue", "excluded_short", "excluded_away")


@dataclass
class _TrackSpan:
    track_id: int
    first_frame: int
    last_frame: int
    frames: int
    first_point: tuple[float, float]
    last_point: tuple[float, float]
    last_bbox_width: float


def load_polygons(
    polygons_file: str | Path,
    include_junction: bool = False,
) -> dict[str, list[tuple[float, float]]]:
    """Load approach polygons and convert their points to numeric pairs."""
    payload = json.loads(Path(polygons_file).read_text(encoding="utf-8"))
    polygons = payload.get("polygons", payload)
    result = {
        approach: [(float(point[0]), float(point[1])) for point in polygons[approach]]
        for approach in APPROACHES
    }
    if include_junction and "junction" in polygons:
        result["junction"] = [
            (float(point[0]), float(point[1])) for point in polygons["junction"]
        ]
    return result


def count_tracks(
    frames: Iterable[Mapping[str, object]],
    polygons: Mapping[str, Sequence[tuple[float, float]]],
    fps: float,
    bin_seconds: int = 60,
    grace_frames: int = 15,
    min_track_seconds: float = 0.5,
    grace_distance_multiplier: float = 1.5,
    junction_center: tuple[float, float] | None = None,
) -> dict[str, dict[str, object]]:
    """Classify unique tracks by inbound movement and report binned totals."""
    if not math.isfinite(fps) or fps <= 0:
        raise ValueError("fps must be finite and greater than zero.")
    if bin_seconds < 1 or grace_frames < 0:
        raise ValueError("bin_seconds must be positive and grace_frames nonnegative.")
    if not math.isfinite(min_track_seconds) or min_track_seconds < 0:
        raise ValueError("min_track_seconds must be finite and nonnegative.")
    if (
        not math.isfinite(grace_distance_multiplier)
        or grace_distance_multiplier < 0
    ):
        raise ValueError("grace_distance_multiplier must be finite and nonnegative.")
    for approach in APPROACHES:
        if approach not in polygons or len(polygons[approach]) < 3:
            raise ValueError(f"Missing or invalid {approach} approach polygon.")

    center = junction_center
    if center is None and "junction" in polygons:
        center = _polygon_center(polygons["junction"])
    if center is None:
        center = _polygon_center(
            [
                point
                for approach in APPROACHES
                for point in polygons[approach]
            ]
        )

    spans: dict[str, dict[int, _TrackSpan]] = {
        approach: {} for approach in APPROACHES
    }
    first_frame = math.inf

    for frame in frames:
        frame_number = int(frame["frame"])
        first_frame = min(first_frame, frame_number)
        for track in frame.get("tracks", []):
            track_id = int(track["track_id"])
            bbox = track["bbox"]
            center_x = (float(bbox[0]) + float(bbox[2])) / 2
            center_y = (float(bbox[1]) + float(bbox[3])) / 2
            approach = next(
                (
                    candidate
                    for candidate in APPROACHES
                    if _point_in_polygon(
                        center_x,
                        center_y,
                        polygons[candidate],
                    )
                ),
                None,
            )
            if approach is None:
                continue

            approach_spans = spans[approach]
            span = approach_spans.get(track_id)
            if span is None:
                span = _TrackSpan(
                    track_id=track_id,
                    first_frame=frame_number,
                    last_frame=frame_number,
                    frames=0,
                    first_point=(center_x, center_y),
                    last_point=(center_x, center_y),
                    last_bbox_width=abs(float(bbox[2]) - float(bbox[0])),
                )
                approach_spans[track_id] = span
            span.last_frame = frame_number
            span.last_point = (center_x, center_y)
            span.last_bbox_width = abs(float(bbox[2]) - float(bbox[0]))
            span.frames += 1

    results = {
        approach: {
            category: {"bins": {}, "total": 0}
            for category in COUNTER_CATEGORIES
        }
        for approach in APPROACHES
    }
    if not math.isfinite(first_frame):
        return results

    for approach in APPROACHES:
        merged_spans = _merge_id_switches(
            list(spans[approach].values()),
            grace_frames,
            grace_distance_multiplier,
        )
        for span in merged_spans:
            category = _classify_track(
                span,
                fps,
                min_track_seconds,
                center,
                int(first_frame),
            )
            bin_number = int((span.first_frame / fps) // bin_seconds)
            entry = results[approach][category]
            bins = entry["bins"]
            bins[bin_number] = bins.get(bin_number, 0) + 1
            entry["total"] += 1

    return results


def _merge_id_switches(
    spans: list[_TrackSpan],
    grace_frames: int,
    distance_multiplier: float,
) -> list[_TrackSpan]:
    """Merge a new ID only when gap and endpoint distance both fit."""
    merged: list[_TrackSpan] = []
    for span in sorted(spans, key=lambda item: (item.first_frame, item.track_id)):
        candidates = [
            old
            for old in merged
            if 0 < span.first_frame - old.last_frame <= grace_frames
            and _distance(old.last_point, span.first_point)
            <= old.last_bbox_width * distance_multiplier
        ]
        if not candidates:
            merged.append(span)
            continue
        old = min(
            candidates,
            key=lambda item: (
                _distance(item.last_point, span.first_point),
                item.track_id,
            ),
        )
        old.last_frame = span.last_frame
        old.frames += span.frames
        old.last_point = span.last_point
        old.last_bbox_width = span.last_bbox_width
    return merged


def _classify_track(
    span: _TrackSpan,
    fps: float,
    min_track_seconds: float,
    junction_center: tuple[float, float],
    first_frame: int,
) -> str:
    if span.first_frame == first_frame:
        return "initial_queue"

    duration_seconds = (span.last_frame - span.first_frame) / fps
    if duration_seconds < min_track_seconds:
        return "excluded_short"

    first_distance = _distance(span.first_point, junction_center)
    last_distance = _distance(span.last_point, junction_center)
    if first_distance - last_distance > 15:
        return "arrivals"
    if last_distance - first_distance > 15:
        return "excluded_away"
    if duration_seconds >= 1.0:
        return "arrivals"
    return "excluded_short"


def _distance(
    first: tuple[float, float],
    second: tuple[float, float],
) -> float:
    return math.hypot(first[0] - second[0], first[1] - second[1])


def _polygon_center(
    polygon: Sequence[tuple[float, float]],
) -> tuple[float, float]:
    if not polygon:
        raise ValueError("Cannot calculate a center for an empty polygon.")
    return (
        math.fsum(point[0] for point in polygon) / len(polygon),
        math.fsum(point[1] for point in polygon) / len(polygon),
    )


def _point_in_polygon(
    x: float,
    y: float,
    polygon: Sequence[tuple[float, float]],
) -> bool:
    inside = False
    for index, (x1, y1) in enumerate(polygon):
        x2, y2 = polygon[(index + 1) % len(polygon)]
        if (y1 > y) != (y2 > y):
            edge_x = x1 + (y - y1) * (x2 - x1) / (y2 - y1)
            if x < edge_x:
                inside = not inside
    return inside
