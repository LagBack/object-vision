"""
Detection engine: wraps Ultralytics YOLO for inference and tracking.

Design notes
------------
* A single `DetectionEngine` instance owns the loaded model. Switching
  models (n/s/m) re-instantiates the underlying YOLO object but keeps the
  same public interface, so the rest of the app never needs to know.
* Tracking is delegated to Ultralytics' built-in `model.track(...)`
  (ByteTrack / BoT-SORT) rather than re-implemented from scratch — this
  is the most robust, production-grade option available and avoids
  shipping a second, weaker tracker. `persist=True` keeps track state
  alive across calls on the same model instance.
* The engine is intentionally stateless with respect to *frames* (no
  frame buffering) so it can be driven by the capture thread at whatever
  cadence the frame-skip setting dictates.
"""

from __future__ import annotations

import logging
import threading
from dataclasses import dataclass
from typing import Optional

import numpy as np
import torch
from ultralytics import YOLO

logger = logging.getLogger(__name__)


@dataclass
class Detection:
    """A single detected object for one frame."""

    track_id: Optional[int]
    class_id: int
    class_name: str
    confidence: float
    x1: float
    y1: float
    x2: float
    y2: float

    @property
    def center(self) -> tuple[float, float]:
        return (self.x1 + self.x2) / 2.0, (self.y1 + self.y2) / 2.0

    @property
    def box(self) -> tuple[int, int, int, int]:
        return int(self.x1), int(self.y1), int(self.x2), int(self.y2)


class DetectionEngine:
    """Loads a YOLO model and runs detection/tracking on frames."""

    def __init__(self) -> None:
        self._model: Optional[YOLO] = None
        self._model_path: str = ""
        self._lock = threading.Lock()
        self.device = self._resolve_device("auto")
        self.last_load_error: Optional[str] = None

    # -- device / model management --------------------------------------
    @staticmethod
    def _resolve_device(requested: str) -> str:
        if requested != "auto":
            return requested
        if torch.cuda.is_available():
            return "cuda:0"
        return "cpu"

    @property
    def is_ready(self) -> bool:
        return self._model is not None

    @property
    def model_name(self) -> str:
        return self._model_path

    def load_model(self, model_path: str, device: str = "auto") -> bool:
        """Load (or switch to) a YOLO model. Thread-safe.

        Returns True on success, False on failure (error stored in
        `last_load_error`).
        """
        with self._lock:
            try:
                resolved_device = self._resolve_device(device)
                logger.info("Loading model '%s' on device '%s'", model_path, resolved_device)
                model = YOLO(model_path)
                model.to(resolved_device)
                self._model = model
                self._model_path = model_path
                self.device = resolved_device
                self.last_load_error = None
                logger.info("Model '%s' loaded successfully.", model_path)
                return True
            except Exception as exc:  # noqa: BLE001 - surface any load failure
                logger.exception("Failed to load model '%s'", model_path)
                self.last_load_error = str(exc)
                self._model = None
                return False

    def reset_tracker(self) -> None:
        """Clear internal tracker state (e.g. after a model switch)."""
        if self._model is not None and hasattr(self._model, "predictor"):
            self._model.predictor = None  # forces a clean tracker on next track() call

    # -- inference --------------------------------------------------------
    def infer(
        self,
        frame: np.ndarray,
        conf: float,
        iou: float,
        tracking_enabled: bool,
        tracker_yaml: str,
        half: bool,
    ) -> list[Detection]:
        """Run detection (optionally with tracking) on a single BGR frame."""
        if self._model is None:
            return []

        use_half = bool(half and self.device.startswith("cuda"))

        try:
            with self._lock:
                if tracking_enabled:
                    results = self._model.track(
                        frame,
                        conf=conf,
                        iou=iou,
                        tracker=tracker_yaml,
                        persist=True,
                        half=use_half,
                        device=self.device,
                        verbose=False,
                    )
                else:
                    results = self._model.predict(
                        frame,
                        conf=conf,
                        iou=iou,
                        half=use_half,
                        device=self.device,
                        verbose=False,
                    )
        except Exception:
            logger.exception("Inference failed on current frame.")
            return []

        return self._parse_results(results)

    def _parse_results(self, results) -> list[Detection]:
        detections: list[Detection] = []
        if not results:
            return detections

        result = results[0]
        boxes = result.boxes
        if boxes is None or len(boxes) == 0:
            return detections

        names = result.names
        xyxy = boxes.xyxy.cpu().numpy()
        confs = boxes.conf.cpu().numpy()
        classes = boxes.cls.cpu().numpy().astype(int)
        ids = boxes.id.cpu().numpy().astype(int) if boxes.id is not None else None

        for i in range(len(xyxy)):
            x1, y1, x2, y2 = xyxy[i]
            detections.append(
                Detection(
                    track_id=int(ids[i]) if ids is not None else None,
                    class_id=int(classes[i]),
                    class_name=names.get(int(classes[i]), str(classes[i])),
                    confidence=float(confs[i]),
                    x1=float(x1),
                    y1=float(y1),
                    x2=float(x2),
                    y2=float(y2),
                )
            )
        return detections
