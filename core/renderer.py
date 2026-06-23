"""
Drawing utilities: renders bounding boxes, labels, ROI zones, and OCR
boxes onto a frame. Kept separate from the detection logic so the
"look" of the app (colors, fonts, box style) can be restyled without
touching inference code.
"""

from __future__ import annotations

import colorsys

import cv2
import numpy as np

from core.detector import Detection
from core.ocr_engine import OCRResult
from core.roi_manager import ROIManager

# Accent palette used throughout the UI (kept in sync with ui/theme.py)
ACCENT = (255, 178, 64)  # BGR - amber accent
ROI_COLOR = (255, 255, 255)
OCR_COLOR = (64, 220, 255)
TEXT_BG_ALPHA = 0.55


def _color_for_class(class_id: int) -> tuple[int, int, int]:
    """Deterministic, visually distinct color per class id (BGR)."""
    hue = (class_id * 0.13) % 1.0
    r, g, b = colorsys.hsv_to_rgb(hue, 0.65, 0.95)
    return int(b * 255), int(g * 255), int(r * 255)


def draw_detections(
    frame: np.ndarray,
    detections: list[Detection],
    show_labels: bool,
    show_confidence: bool,
    show_track_ids: bool,
) -> np.ndarray:
    for det in detections:
        x1, y1, x2, y2 = det.box
        color = _color_for_class(det.class_id)
        cv2.rectangle(frame, (x1, y1), (x2, y2), color, 2, lineType=cv2.LINE_AA)

        if not (show_labels or show_confidence or show_track_ids):
            continue

        parts = []
        if show_labels:
            parts.append(det.class_name)
        if show_track_ids and det.track_id is not None:
            parts.append(f"#{det.track_id}")
        if show_confidence:
            parts.append(f"{det.confidence * 100:.1f}%")
        label = "  ".join(parts)

        (tw, th), baseline = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.5, 1)
        label_y1 = max(0, y1 - th - baseline - 6)
        overlay = frame.copy()
        cv2.rectangle(overlay, (x1, label_y1), (x1 + tw + 10, y1), color, -1)
        cv2.addWeighted(overlay, TEXT_BG_ALPHA, frame, 1 - TEXT_BG_ALPHA, 0, frame)
        cv2.putText(
            frame,
            label,
            (x1 + 5, y1 - baseline - 3),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.5,
            (255, 255, 255),
            1,
            cv2.LINE_AA,
        )
    return frame


def draw_roi_zones(frame: np.ndarray, roi_manager: ROIManager) -> np.ndarray:
    if not roi_manager.zones:
        return frame
    for zone in roi_manager.zones:
        cv2.rectangle(frame, (zone.x1, zone.y1), (zone.x2, zone.y2), ROI_COLOR, 1, cv2.LINE_AA)
        cv2.putText(
            frame,
            "ROI",
            (zone.x1 + 4, zone.y1 + 16),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.45,
            ROI_COLOR,
            1,
            cv2.LINE_AA,
        )
    return frame


def draw_ocr_results(frame: np.ndarray, results: list[OCRResult]) -> np.ndarray:
    for res in results:
        x1, y1, x2, y2 = res.box
        cv2.rectangle(frame, (x1, y1), (x2, y2), OCR_COLOR, 1, cv2.LINE_AA)
        cv2.putText(
            frame,
            res.text[:24],
            (x1, max(0, y1 - 5)),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.45,
            OCR_COLOR,
            1,
            cv2.LINE_AA,
        )
    return frame
