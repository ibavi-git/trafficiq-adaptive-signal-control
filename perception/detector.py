"""Run YOLOv8 tracking once and cache per-frame track detections."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Iterator


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_VIDEO = PROJECT_ROOT / "data" / "Intersection.mp4"
DEFAULT_OUTPUT = PROJECT_ROOT / "data" / "tracks.json"
DEFAULT_MODEL = "yolov8s.pt"
TRACKED_CLASSES = {2: "car", 3: "motorcycle", 5: "bus", 7: "truck"}
TRACKED_CLASS_IDS = tuple(TRACKED_CLASSES)


def run_detector(
    video_file: str | Path = DEFAULT_VIDEO,
    output_file: str | Path = DEFAULT_OUTPUT,
    model_name: str = DEFAULT_MODEL,
    confidence: float = 0.25,
    device: str = "cpu",
    persist_tracking: bool = True,
) -> Path:
    """Track supported vehicles over a clip and write a JSON cache."""
    if confidence < 0 or confidence > 1:
        raise ValueError("confidence must be between zero and one.")
    video_path = Path(video_file).resolve(strict=True)
    output_path = Path(output_file)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    try:
        from ultralytics import YOLO
    except ImportError as exc:
        raise RuntimeError(
            "Ultralytics is not installed. Run pip install ultralytics "
            "before running the detector."
        ) from exc

    model = YOLO(model_name)
    frames: list[dict[str, object]] = []
    results = model.track(
        source=str(video_path),
        classes=list(TRACKED_CLASS_IDS),
        conf=confidence,
        device=device,
        persist=persist_tracking,
        tracker="bytetrack.yaml",
        stream=True,
        verbose=False,
    )
    for frame_number, result in enumerate(results):
        frames.append(
            {
                "frame": frame_number,
                "tracks": _extract_tracks(result),
            }
        )

    payload = {
        "video": str(video_path),
        "model": model_name,
        "tracker": "bytetrack.yaml",
        "class_filter": list(TRACKED_CLASS_IDS),
        "frames": frames,
    }
    output_path.write_text(
        json.dumps(payload, indent=2, sort_keys=True),
        encoding="utf-8",
    )
    return output_path


def _extract_tracks(result: object) -> list[dict[str, object]]:
    boxes = getattr(result, "boxes", None)
    if boxes is None:
        return []

    xyxy = getattr(boxes, "xyxy", None)
    ids = getattr(boxes, "id", None)
    classes = getattr(boxes, "cls", None)
    confidences = getattr(boxes, "conf", None)
    if xyxy is None or ids is None or classes is None or confidences is None:
        return []

    tracks: list[dict[str, object]] = []
    for index, box in enumerate(xyxy):
        class_id = int(classes[index].item())
        if class_id not in TRACKED_CLASSES:
            continue
        track_id = ids[index]
        if track_id is None:
            continue
        left, top, right, bottom = (float(value) for value in box.tolist())
        tracks.append(
            {
                "track_id": int(track_id.item()),
                "class_id": class_id,
                "class_name": TRACKED_CLASSES[class_id],
                "bbox": [left, top, right, bottom],
                "confidence": float(confidences[index].item()),
            }
        )
    return tracks


def iter_cached_tracks(cache_file: str | Path) -> Iterator[dict[str, object]]:
    """Yield track frames from a detector cache."""
    payload = json.loads(Path(cache_file).read_text(encoding="utf-8"))
    yield from payload["frames"]
