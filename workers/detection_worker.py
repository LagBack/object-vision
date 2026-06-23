"""
DetectionWorker: runs on a dedicated QThread and owns the entire
capture -> infer -> annotate -> emit pipeline so the UI thread is never
blocked. This is what keeps the interface responsive at high FPS.

Threading model
----------------
* QThread.run() contains a tight loop: grab a frame, optionally skip
  inference on it (frame_skip), run YOLO detect/track, run OCR every
  N frames if enabled, filter by ROI, draw annotations, and emit a
  QImage + stats dict back to the UI thread via signals.
* All mutable settings are read from a `config.settings.AppSettings`
  instance at the top of each loop iteration, so changes made in the
  Settings panel take effect on the very next frame with no restart.
"""

from __future__ import annotations

import logging
import time

import cv2
import numpy as np
from PySide6.QtCore import QObject, QThread, Signal
from PySide6.QtGui import QImage

from config.settings import AppSettings
from core.detector import DetectionEngine
from core.ocr_engine import OCREngine
from core.renderer import draw_detections, draw_ocr_results, draw_roi_zones
from core.roi_manager import ROIManager
from core.video_stream import VideoStream
from data.logger import DetectionLogger
from utils.helpers import FPSCounter

logger = logging.getLogger(__name__)


class DetectionWorker(QObject):
    """Lives inside a QThread; emits results back to the GUI thread."""

    frame_ready = Signal(QImage)
    stats_ready = Signal(dict)
    ocr_text_ready = Signal(list)
    log_entry_ready = Signal(str, float, object)  # name, conf, track_id
    error_occurred = Signal(str)
    model_status_changed = Signal(str)
    started_successfully = Signal()
    stopped = Signal()

    def __init__(
        self,
        settings: AppSettings,
        engine: DetectionEngine,
        ocr_engine: OCREngine,
        roi_manager: ROIManager,
        detection_logger: DetectionLogger,
    ) -> None:
        super().__init__()
        self.settings = settings
        self.engine = engine
        self.ocr_engine = ocr_engine
        self.roi_manager = roi_manager
        self.detection_logger = detection_logger

        self._running = False
        self._frame_counter = 0
        self._fps_counter = FPSCounter(window=30)
        self._stream: VideoStream | None = None

    # -- control ------------------------------------------------------
    def stop(self) -> None:
        self._running = False

    # -- main loop ------------------------------------------------------
    def run(self) -> None:
        self._running = True
        self._stream = VideoStream(
            self.settings.camera_index,
            self.settings.capture_width,
            self.settings.capture_height,
            self.settings.target_capture_fps,
        )
        if not self._stream.open():
            self.error_occurred.emit(
                f"Could not open camera index {self.settings.camera_index}. "
                "Check that it is connected and not in use by another app."
            )
            self.stopped.emit()
            return

        self.model_status_changed.emit(f"Loading {self.settings.model_key}...")
        if not self.engine.is_ready or self.engine.model_name != self.settings.model_path():
            ok = self.engine.load_model(self.settings.model_path(), self.settings.device)
            if not ok:
                self.error_occurred.emit(
                    f"Failed to load model: {self.engine.last_load_error}"
                )
                self._stream.release()
                self.stopped.emit()
                return

        self.model_status_changed.emit(f"Running ({self.engine.device})")
        self.started_successfully.emit()

        while self._running:
            ok, frame = self._stream.read()
            if not ok or frame is None:
                logger.warning("Frame grab failed; retrying...")
                time.sleep(0.05)
                continue

            self._frame_counter += 1
            skip = max(0, self.settings.frame_skip)
            run_inference = (skip == 0) or (self._frame_counter % (skip + 1) == 0)

            active_ids: set[int] = set()

            if run_inference:
                detections = self.engine.infer(
                    frame,
                    conf=self.settings.confidence_threshold,
                    iou=self.settings.iou_threshold,
                    tracking_enabled=self.settings.tracking_enabled,
                    tracker_yaml=self.settings.tracker_path(),
                    half=self.settings.half_precision,
                )

                if self.roi_manager.enabled and self.roi_manager.zones:
                    detections = [
                        d for d in detections
                        if self.roi_manager.point_in_any_zone(*d.center)
                    ]

                for det in detections:
                    self.detection_logger.log(det.class_name, det.confidence, det.track_id)
                    self.log_entry_ready.emit(det.class_name, det.confidence, det.track_id)
                    if det.track_id is not None:
                        active_ids.add(det.track_id)

                self._last_detections = detections
            else:
                detections = getattr(self, "_last_detections", [])

            self.detection_logger.stats.update_active(active_ids)

            annotated = frame.copy()
            annotated = draw_detections(
                annotated,
                detections,
                self.settings.show_labels,
                self.settings.show_confidence,
                self.settings.show_track_ids,
            )
            if self.roi_manager.enabled:
                annotated = draw_roi_zones(annotated, self.roi_manager)

            if self.settings.ocr_enabled:
                self.ocr_engine.ensure_initialized(self.engine.device.startswith("cuda"))
                if (
                    self.ocr_engine.is_available
                    and self._frame_counter % max(1, self.settings.ocr_every_n_frames) == 0
                ):
                    ocr_results = self.ocr_engine.read(frame)
                    self._last_ocr = ocr_results
                    if ocr_results:
                        self.ocr_text_ready.emit(
                            [(r.text, r.confidence) for r in ocr_results]
                        )
                annotated = draw_ocr_results(annotated, getattr(self, "_last_ocr", []))

            fps = self._fps_counter.tick()
            self._last_frame = frame
            self._last_annotated = annotated

            qimg = self._to_qimage(annotated)
            self.frame_ready.emit(qimg)

            self.stats_ready.emit(
                {
                    "fps": fps,
                    "total_detections": self.detection_logger.stats.total_detections,
                    "active_tracked": len(active_ids),
                    "average_confidence": self.detection_logger.stats.average_confidence,
                    "runtime": self.detection_logger.runtime_seconds,
                }
            )

        if self._stream is not None:
            self._stream.release()
        self.model_status_changed.emit("Stopped")
        self.stopped.emit()

    @staticmethod
    def _to_qimage(frame_bgr: np.ndarray) -> QImage:
        rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
        h, w, ch = rgb.shape
        return QImage(rgb.data, w, h, ch * w, QImage.Format.Format_RGB888).copy()

    def get_last_annotated_frame(self) -> np.ndarray | None:
        return getattr(self, "_last_annotated", None)

    def get_last_raw_frame(self) -> np.ndarray | None:
        return getattr(self, "_last_frame", None)


def make_worker_thread(worker: DetectionWorker) -> QThread:
    """Create a QThread and move the worker onto it (standard Qt pattern).

    Caller is responsible for connecting `thread.started` to
    `worker.run` and for calling `thread.start()`.
    """
    thread = QThread()
    worker.moveToThread(thread)
    return thread
