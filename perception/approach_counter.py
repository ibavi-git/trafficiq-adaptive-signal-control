"""Assign tracked vehicles to approach polygons and count 60-second demand."""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Iterable, Mapping, Sequence

APPROACHES = ("north", "south", "east", "west")


def load_polygons(polygons_file: str | Path) -> dict[str, list[tuple[float, float]]]:
    """Load approach polygons and convert their points to numeric pairs."""
    payload = json.loads(Path(polygons_file).read_text(encoding="utf-8"))
    polygons = payload.get("polygons", payload)
    return {
        approach: [(float(point[0]), float(point[1])) for point in polygons[approach]]
        for approach in APPROACHES
    }


def count_tracks(
    frames: Iterable[Mapping[str, object]],
    polygons: Mapping[str, Sequence[tuple[float, float]]],
    fps: float,
    bin_seconds: int = 60,
    grace_frames: int = 15,
) -> dict[str, dict[int, int]]:
    """Count unique tracks entering each approach in fixed time bins."""
    if fps <= 0:
        raise ValueError("fps must be greater than zero.")
    if bin_seconds < 1 or grace_frames < 0:
        raise ValueError("bin_seconds must be positive and grace_frames nonnegative.")

    seen: dict[str, set[int]] = {approach: set() for approach in APPROACHES}
    bins: dict[str, dict[int, int]] = {
        approach: {} for approach in APPROACHES
    }
    grace_until: dict[int, int] = {}
    last_seen: dict[int, tuple[str, int]] = {}
    substitute_ids: dict[int, int] = {}

    for frame in frames:
        frame_number = int(frame["frame"])
        visible_ids: set[int] = set()
        for track in frame.get("tracks", []):
            track_id = int(track["track_id"])
            visible_ids.add(track_id)
            bbox = track["bbox"]
            center_x = (float(bbox[0]) + float(bbox[2])) / 2
            center_y = (float(bbox[1]) + float(bbox[3])) / 2

            approach = _point_in_polygons(
                center_x,
                center_y,
                polygons,
            )
            if approach is None:
                continue

            canonical_id = substitute_ids.get(track_id, track_id)
            if track_id not in substitute_ids:
                substitute_ids[track_id] = _resolve_switch(
                    track_id,
                    canonical_id,
                    approach,
                    frame_number,
                    grace_frames,
                    grace_until,
                    last_seen,
                )
            canonical_id = substitute_ids[track_id]
            last_seen[canonical_id] = (approach, frame_number)
            if canonical_id not in seen[approach]:
                seen[approach].add(canonical_id)
                bin_number = int((frame_number / fps) // bin_seconds)
                bins[approach][bin_number] = bins[approach].get(bin_number, 0) + 1

        for track_id in list(grace_until):
            if track_id not in visible_ids and grace_until[track_id] < frame_number:
                grace_until.pop(track_id, None)

    return bins


def _resolve_switch(
    track_id: int,
    canonical_id: int,
    approach: str,
    frame_number: int,
    grace_frames: int,
    grace_until: dict[int, int],
    last_seen: dict[int, tuple[str, int]],
) -> int:
    """Reuse an old canonical ID briefly when a ByteTrack ID changes."""
    del track_id
    candidate: int | None = None
    newest_gap = 10**9
    for old_id, (old_approach, old_frame) in last_seen.items():
        gap = frame_number - old_frame
        if old_approach == approach and 0 < gap <= grace_frames:
            if gap < newest_gap:
                newest_gap = gap
                candidate = old_id
    if candidate is not None:
        grace_until[candidate] = frame_number + grace_frames
        return candidate
    return canonical_id


def _point_in_polygons(
    x: float,
    y: float,
    polygons: Mapping[str, Sequence[tuple[float, float]]],
) -> str | None:
    matches = [
        approach
        for approach in APPROACHES
        if _point_in_polygon(x, y, polygons[approach])
    ]
    return matches[0] if matches else None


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
