""" assembles the toolbar, live video view, and the tabbed side """

from __future__ import annotations

import logging
from pathlib import Path

import cv2
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QCloseEvent, QImage
from PySide6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QStatusBar,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from config.settings import AppSettings, LOG_DIR, SNAPSHOT_DIR
from core.detector import DetectionEngine
from core.ocr_engine import OCREngine
from core.roi_manager import ROIManager
from data.logger import DetectionLogger
from ui.theme import ACCENT_HEX, GREEN_HEX, RED_HEX
from ui.widgets.log_panel import LogPanel
from ui.widgets.ocr_panel import OCRPanel
from ui.widgets.settings_panel import SettingsPanel
from ui.widgets.stats_panel import StatsPanel
from ui.widgets.video_widget import VideoWidget
from utils.helpers import list_available_cameras
from workers.detection_worker import DetectionWorker, make_worker_thread

logger = logging.getLogger(__name__)


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("Object Vision Pro — Real-Time Detection Suite")
        self.resize(1480, 900)

        self.settings = AppSettings.load()
        self.engine = DetectionEngine()
        self.ocr_engine = OCREngine()
        self.roi_manager = ROIManager()
        self.roi_manager.enabled = self.settings.roi_enabled
        self.detection_logger = DetectionLogger(max_entries=self.settings.max_log_entries)

        self._worker: DetectionWorker | None = None
        self._thread = None
        self._is_running = False

        self._build_ui()
        self._populate_cameras()
        self.settings_panel.set_device_label(self.engine.device)

    # -- UI construction ------------------------------------------------------
    def _build_ui(self) -> None:
        central = QWidget()
        root_layout = QHBoxLayout(central)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        # Left column: top bar + video
        left_column = QWidget()
        left_layout = QVBoxLayout(left_column)
        left_layout.setContentsMargins(12, 10, 8, 10)
        left_layout.setSpacing(10)

        left_layout.addWidget(self._build_top_bar())

        self.video_widget = VideoWidget()
        self.video_widget.roi_drawn.connect(self._on_roi_drawn)
        left_layout.addWidget(self.video_widget, stretch=1)

        root_layout.addWidget(left_column, stretch=3)

        # Right column: tabbed dock
        self.side_dock = QFrame()
        self.side_dock.setObjectName("SideDock")
        self.side_dock.setFixedWidth(380)
        side_layout = QVBoxLayout(self.side_dock)
        side_layout.setContentsMargins(12, 12, 12, 12)

        self.tabs = QTabWidget()
        self.stats_panel = StatsPanel()
        self.log_panel = LogPanel()
        self.log_panel.set_export_callback(self._export_log)
        self.ocr_panel = OCRPanel()
        self.settings_panel = SettingsPanel(self.settings)

        self.tabs.addTab(self.stats_panel, "Stats")
        self.tabs.addTab(self.log_panel, "Log")
        self.tabs.addTab(self.ocr_panel, "OCR")
        self.tabs.addTab(self.settings_panel, "Settings")
        side_layout.addWidget(self.tabs)

        root_layout.addWidget(self.side_dock)

        self.setCentralWidget(central)

        status_bar = QStatusBar()
        self.setStatusBar(status_bar)
        self.runtime_status_label = QLabel("Idle")
        status_bar.addWidget(self.runtime_status_label)

        self._connect_settings_signals()

    def _build_top_bar(self) -> QFrame:
        bar = QFrame()
        bar.setObjectName("TopBar")
        layout = QHBoxLayout(bar)
        layout.setContentsMargins(12, 8, 12, 8)
        layout.setSpacing(12)

        app_title = QLabel("OBJECT VISION PRO")
        app_title.setStyleSheet(f"font-weight: 800; font-size: 15px; color: {ACCENT_HEX};")
        layout.addWidget(app_title)
        layout.addSpacing(20)

        layout.addWidget(QLabel("Camera:"))
        self.camera_combo = QComboBox()
        self.camera_combo.setMinimumWidth(100)
        self.camera_combo.currentIndexChanged.connect(self._on_camera_changed)
        layout.addWidget(self.camera_combo)

        self.start_button = QPushButton("Start Detection")
        self.start_button.setObjectName("StartButton")
        self.start_button.clicked.connect(self.start_detection)
        layout.addWidget(self.start_button)

        self.stop_button = QPushButton("Stop")
        self.stop_button.setObjectName("StopButton")
        self.stop_button.clicked.connect(self.stop_detection)
        self.stop_button.setEnabled(False)
        layout.addWidget(self.stop_button)

        self.snapshot_button = QPushButton("Snapshot")
        self.snapshot_button.clicked.connect(self.capture_snapshot)
        self.snapshot_button.setEnabled(False)
        layout.addWidget(self.snapshot_button)

        layout.addStretch()

        self.fps_label = QLabel("FPS: --")
        self.fps_label.setStyleSheet("color: #9aa0aa; font-weight: 600;")
        layout.addWidget(self.fps_label)

        self.model_status_badge = QLabel("MODEL: IDLE")
        self.model_status_badge.setObjectName("StatusBadge")
        self.model_status_badge.setStyleSheet(
            f"background-color: #2a2e35; color: {RED_HEX};"
        )
        layout.addWidget(self.model_status_badge)

        return bar

    def _connect_settings_signals(self) -> None:
        self.settings_panel.model_changed.connect(self._on_model_changed)
        self.settings_panel.roi_toggled.connect(self._on_roi_toggled)
        self.settings_panel.roi_clear_requested.connect(self._on_roi_clear)
        self.settings_panel.roi_draw_button.toggled.connect(self.video_widget.set_roi_mode)
        self.settings_panel.ocr_toggled.connect(self._on_ocr_toggled)

    # -- camera discovery ----------------------------------------------------
    def _populate_cameras(self) -> None:
        self.camera_combo.blockSignals(True)
        self.camera_combo.clear()
        cameras = list_available_cameras()
        for idx in cameras:
            self.camera_combo.addItem(f"Camera {idx}", idx)
        self.camera_combo.blockSignals(False)

    def _on_camera_changed(self, index: int) -> None:
        cam_idx = self.camera_combo.currentData()
        if cam_idx is not None:
            self.settings.camera_index = cam_idx

    # -- detection lifecycle --------------------------------------------------
    def start_detection(self) -> None:
        if self._is_running:
            return

        self._worker = DetectionWorker(
            self.settings, self.engine, self.ocr_engine, self.roi_manager, self.detection_logger
        )
        self._thread = make_worker_thread(self._worker)

        self._worker.frame_ready.connect(self.video_widget.update_frame)
        self._worker.stats_ready.connect(self._on_stats_update)
        self._worker.log_entry_ready.connect(self._on_log_entry)
        self._worker.ocr_text_ready.connect(self.ocr_panel.add_results)
        self._worker.error_occurred.connect(self._on_worker_error)
        self._worker.model_status_changed.connect(self._on_model_status_changed)
        self._worker.started_successfully.connect(self._on_started)
        self._worker.stopped.connect(self._on_stopped)

        self._thread.started.connect(self._worker.run)
        self._thread.start()

        self.start_button.setEnabled(False)
        self.model_status_badge.setText("MODEL: LOADING...")
        self.model_status_badge.setStyleSheet("background-color: #2a2e35; color: #ffb240;")

    def stop_detection(self) -> None:
        if self._worker is not None:
            self._worker.stop()
        self.stop_button.setEnabled(False)

    def _on_started(self) -> None:
        self._is_running = True
        self.stop_button.setEnabled(True)
        self.snapshot_button.setEnabled(True)
        self.runtime_status_label.setText("Detection running")

    def _on_stopped(self) -> None:
        self._is_running = False
        self.start_button.setEnabled(True)
        self.stop_button.setEnabled(False)
        self.snapshot_button.setEnabled(False)
        self.runtime_status_label.setText("Idle")
        self.model_status_badge.setText("MODEL: IDLE")
        self.model_status_badge.setStyleSheet(f"background-color: #2a2e35; color: {RED_HEX};")
        self.fps_label.setText("FPS: --")
        if self._thread is not None:
            self._thread.quit()
            self._thread.wait(2000)
        self._worker = None
        self._thread = None

    def _on_worker_error(self, message: str) -> None:
        QMessageBox.critical(self, "Detection Error", message)

    def _on_model_status_changed(self, status: str) -> None:
        self.model_status_badge.setText(f"MODEL: {status.upper()}")
        if "running" in status.lower():
            self.model_status_badge.setStyleSheet(f"background-color: #1f3a2b; color: {GREEN_HEX};")
        elif "loading" in status.lower():
            self.model_status_badge.setStyleSheet(f"background-color: #2a2e35; color: {ACCENT_HEX};")
        else:
            self.model_status_badge.setStyleSheet(f"background-color: #2a2e35; color: {RED_HEX};")

    # -- live data updates ----------------------------------------------------
    def _on_stats_update(self, stats: dict) -> None:
        self.fps_label.setText(f"FPS: {stats.get('fps', 0):.1f}")
        unique_count = len(self.detection_logger.stats.seen_track_ids)
        self.stats_panel.update_stats(stats, unique_count)

    def _on_log_entry(self, name: str, confidence: float, track_id) -> None:
        from datetime import datetime

        ts = datetime.now().strftime("%H:%M:%S")
        self.log_panel.add_entry(ts, name, confidence, track_id)

    # -- model / ROI / OCR settings reactions ----------------------------------
    def _on_model_changed(self, model_key: str) -> None:
        # The worker checks settings.model_key on its next iteration via the
        # engine's load_model guard, so a live switch just needs the engine
        # to reload next frame. We force it eagerly here if running.
        if self._worker is not None:
            ok = self.engine.load_model(self.settings.model_path(), self.settings.device)
            if not ok:
                QMessageBox.warning(
                    self, "Model Switch Failed", f"Could not load {model_key}: {self.engine.last_load_error}"
                )

    def _on_roi_toggled(self, enabled: bool) -> None:
        self.roi_manager.enabled = enabled

    def _on_roi_clear(self) -> None:
        self.roi_manager.clear()

    def _on_roi_drawn(self, x1: int, y1: int, x2: int, y2: int) -> None:
        self.roi_manager.add_zone(x1, y1, x2, y2)
        self.settings_panel.roi_draw_button.setChecked(False)

    def _on_ocr_toggled(self, enabled: bool) -> None:
        if enabled:
            self.ocr_panel.set_status("Initializing OCR engine (first run may take a few seconds)...")
        else:
            self.ocr_panel.set_status(
                "Enable OCR in Settings to read signs, labels, packaging and plates from the live feed."
            )

    # -- snapshot system -------------------------------------------------------
    def capture_snapshot(self) -> None:
        if self._worker is None:
            return
        frame = self._worker.get_last_annotated_frame()
        if frame is None:
            QMessageBox.information(self, "Snapshot", "No frame available yet.")
            return

        from datetime import datetime
        import json

        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        image_path = SNAPSHOT_DIR / f"snapshot_{ts}.png"
        meta_path = SNAPSHOT_DIR / f"snapshot_{ts}.json"

        cv2.imwrite(str(image_path), frame)
        metadata = {
            "timestamp": datetime.now().isoformat(),
            "model": self.engine.model_name,
            "device": self.engine.device,
            "recent_detections": [e.to_dict() for e in self.detection_logger.recent(20)],
        }
        meta_path.write_text(json.dumps(metadata, indent=2))

        self.statusBar().showMessage(f"Snapshot saved: {image_path.name}", 4000)

    # -- log export --------------------------------------------------------------
    def _export_log(self, path: str) -> None:
        ok = self.detection_logger.export_json(Path(path))
        if ok:
            self.statusBar().showMessage(f"Log exported to {path}", 4000)
        else:
            QMessageBox.warning(self, "Export Failed", "Could not export the detection log.")

    # -- lifecycle -----------------------------------------------------------
    def closeEvent(self, event: QCloseEvent) -> None:
        self.settings.save()
        if self._worker is not None:
            self._worker.stop()
            if self._thread is not None:
                self._thread.quit()
                self._thread.wait(2000)
        event.accept()
