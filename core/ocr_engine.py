"""
OCR engine for reading text visible in the camera feed (signs, labels,
packaging, plates, etc).

EasyOCR is used because it ships its own detector + recognizer pipeline
(no separate Tesseract install required on Windows) and runs on GPU when
available. The reader is initialized lazily on a background thread the
first time OCR is enabled, since loading its models can take a few
seconds and must not block the UI.
"""

from __future__ import annotations

import logging
import threading
from dataclasses import dataclass

import numpy as np

logger = logging.getLogger(__name__)


@dataclass
class OCRResult:
    text: str
    confidence: float
    box: tuple[int, int, int, int]  # x1, y1, x2, y2


class OCREngine:
    """Thread-safe, lazily-initialized OCR wrapper."""

    def __init__(self) -> None:
        self._reader = None
        self._init_lock = threading.Lock()
        self._init_error: str | None = None
        self._initializing = False

    @property
    def is_available(self) -> bool:
        return self._reader is not None

    @property
    def init_error(self) -> str | None:
        return self._init_error

    def ensure_initialized(self, use_gpu: bool) -> None:
        """Kick off (or wait for) lazy initialization. Safe to call often."""
        if self._reader is not None or self._initializing:
            return
        with self._init_lock:
            if self._reader is not None or self._initializing:
                return
            self._initializing = True
            try:
                import easyocr  # imported here to keep startup fast if unused

                logger.info("Initializing EasyOCR reader (gpu=%s)...", use_gpu)
                self._reader = easyocr.Reader(["en"], gpu=use_gpu, verbose=False)
                logger.info("EasyOCR ready.")
            except Exception as exc:  # noqa: BLE001
                logger.exception("EasyOCR failed to initialize.")
                self._init_error = str(exc)
            finally:
                self._initializing = False

    def read(self, frame: np.ndarray, min_confidence: float = 0.4) -> list[OCRResult]:
        if self._reader is None:
            return []
        try:
            raw = self._reader.readtext(frame)
        except Exception:
            logger.exception("OCR read failed on current frame.")
            return []

        results: list[OCRResult] = []
        for box_points, text, conf in raw:
            if conf < min_confidence or not text.strip():
                continue
            xs = [p[0] for p in box_points]
            ys = [p[1] for p in box_points]
            results.append(
                OCRResult(
                    text=text.strip(),
                    confidence=float(conf),
                    box=(int(min(xs)), int(min(ys)), int(max(xs)), int(max(ys))),
                )
            )
        return results
