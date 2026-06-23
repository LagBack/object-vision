"""
Centralized configuration system for Object Vision Pro.

All tunable parameters live here so the rest of the application never
hardcodes a magic number. Settings are mutable at runtime (the Settings
panel in the UI edits this object directly) and can be persisted to /
loaded from a JSON file on disk.
"""

from __future__ import annotations

import json
import logging
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
ROOT_DIR = Path(__file__).resolve().parent.parent
LOG_DIR = ROOT_DIR / "logs"
SNAPSHOT_DIR = ROOT_DIR / "snapshots"
CONFIG_FILE = ROOT_DIR / "config" / "user_config.json"

LOG_DIR.mkdir(parents=True, exist_ok=True)
SNAPSHOT_DIR.mkdir(parents=True, exist_ok=True)

# Available detection models. Ultralytics will auto-download weights on
# first use if they are not already cached locally.
AVAILABLE_MODELS = {
    "YOLOv8n (Fastest)": "yolov8n.pt",
    "YOLOv8s (Balanced)": "yolov8s.pt",
    "YOLOv8m (Most Accurate)": "yolov8m.pt",
}

AVAILABLE_TRACKERS = {
    "ByteTrack": "bytetrack.yaml",
    "BoT-SORT": "botsort.yaml",
}


@dataclass
class AppSettings:
    """Mutable, persistable application configuration."""

    # Camera
    camera_index: int = 0
    capture_width: int = 1280
    capture_height: int = 720
    target_capture_fps: int = 30

    # Model / inference
    model_key: str = "YOLOv8n (Fastest)"
    confidence_threshold: float = 0.45
    iou_threshold: float = 0.45
    device: str = "auto"  # "auto" | "cpu" | "cuda:0"
    half_precision: bool = True
    frame_skip: int = 0  # number of frames to skip between inferences

    # Tracking
    tracking_enabled: bool = True
    tracker_key: str = "ByteTrack"

    # ROI
    roi_enabled: bool = False

    # OCR
    ocr_enabled: bool = False
    ocr_every_n_frames: int = 10

    # UI / misc
    show_labels: bool = True
    show_confidence: bool = True
    show_track_ids: bool = True
    max_log_entries: int = 5000

    def model_path(self) -> str:
        return AVAILABLE_MODELS.get(self.model_key, "yolov8n.pt")

    def tracker_path(self) -> str:
        return AVAILABLE_TRACKERS.get(self.tracker_key, "bytetrack.yaml")

    # -- persistence ---------------------------------------------------
    def save(self, path: Path = CONFIG_FILE) -> None:
        try:
            path.write_text(json.dumps(asdict(self), indent=2))
            logger.info("Settings saved to %s", path)
        except OSError as exc:
            logger.error("Failed to save settings: %s", exc)

    @classmethod
    def load(cls, path: Path = CONFIG_FILE) -> "AppSettings":
        if not path.exists():
            return cls()
        try:
            data: dict[str, Any] = json.loads(path.read_text())
            valid_keys = {f for f in cls.__dataclass_fields__}
            filtered = {k: v for k, v in data.items() if k in valid_keys}
            return cls(**filtered)
        except (OSError, json.JSONDecodeError, TypeError) as exc:
            logger.warning("Failed to load settings (%s); using defaults.", exc)
            return cls()


# Global singleton settings instance, created once at import time.
settings = AppSettings.load()
