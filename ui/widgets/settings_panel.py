"""SettingsPanel: lets the user tune detection/tracking/OCR/ROI behavior live."""

from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QFormLayout,
    QGroupBox,
    QLabel,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from config.settings import AVAILABLE_MODELS, AVAILABLE_TRACKERS, AppSettings


class SettingsPanel(QWidget):
    """Emits granular signals so MainWindow can react (e.g. reload model)."""

    model_changed = Signal(str)
    tracker_toggled = Signal(bool)
    roi_toggled = Signal(bool)
    ocr_toggled = Signal(bool)
    roi_clear_requested = Signal()
    settings_applied = Signal()

    def __init__(self, settings: AppSettings, parent=None) -> None:
        super().__init__(parent)
        self.settings = settings
        layout = QVBoxLayout(self)

        title = QLabel("SETTINGS")
        title.setObjectName("SectionTitle")
        layout.addWidget(title)

        layout.addWidget(self._build_model_group())
        layout.addWidget(self._build_tracking_group())
        layout.addWidget(self._build_roi_group())
        layout.addWidget(self._build_ocr_group())
        layout.addWidget(self._build_display_group())
        layout.addStretch()

    # -- groups -------------------------------------------------------------
    def _build_model_group(self) -> QGroupBox:
        box = QGroupBox("Model & Inference")
        form = QFormLayout(box)

        self.model_combo = QComboBox()
        self.model_combo.addItems(list(AVAILABLE_MODELS.keys()))
        self.model_combo.setCurrentText(self.settings.model_key)
        self.model_combo.currentTextChanged.connect(self._on_model_changed)
        form.addRow("Model", self.model_combo)

        self.conf_spin = QDoubleSpinBox()
        self.conf_spin.setRange(0.05, 0.95)
        self.conf_spin.setSingleStep(0.05)
        self.conf_spin.setValue(self.settings.confidence_threshold)
        self.conf_spin.valueChanged.connect(self._on_conf_changed)
        form.addRow("Confidence", self.conf_spin)

        self.iou_spin = QDoubleSpinBox()
        self.iou_spin.setRange(0.05, 0.95)
        self.iou_spin.setSingleStep(0.05)
        self.iou_spin.setValue(self.settings.iou_threshold)
        self.iou_spin.valueChanged.connect(self._on_iou_changed)
        form.addRow("IoU Threshold", self.iou_spin)

        self.frame_skip_spin = QSpinBox()
        self.frame_skip_spin.setRange(0, 10)
        self.frame_skip_spin.setValue(self.settings.frame_skip)
        self.frame_skip_spin.setToolTip(
            "Number of frames to skip between inference passes. Increase on slower hardware."
        )
        self.frame_skip_spin.valueChanged.connect(self._on_frame_skip_changed)
        form.addRow("Frame Skip", self.frame_skip_spin)

        self.half_checkbox = QCheckBox("Use FP16 half-precision (CUDA only)")
        self.half_checkbox.setChecked(self.settings.half_precision)
        self.half_checkbox.toggled.connect(self._on_half_toggled)
        form.addRow(self.half_checkbox)

        self.device_label = QLabel("Device: detecting...")
        self.device_label.setStyleSheet("color: #8d939e;")
        form.addRow(self.device_label)

        return box

    def _build_tracking_group(self) -> QGroupBox:
        box = QGroupBox("Object Tracking")
        form = QFormLayout(box)

        self.tracking_checkbox = QCheckBox("Enable tracking (persistent IDs)")
        self.tracking_checkbox.setChecked(self.settings.tracking_enabled)
        self.tracking_checkbox.toggled.connect(self._on_tracking_toggled)
        form.addRow(self.tracking_checkbox)

        self.tracker_combo = QComboBox()
        self.tracker_combo.addItems(list(AVAILABLE_TRACKERS.keys()))
        self.tracker_combo.setCurrentText(self.settings.tracker_key)
        self.tracker_combo.currentTextChanged.connect(self._on_tracker_changed)
        form.addRow("Tracker", self.tracker_combo)

        return box

    def _build_roi_group(self) -> QGroupBox:
        box = QGroupBox("Region of Interest (ROI)")
        layout = QVBoxLayout(box)

        self.roi_checkbox = QCheckBox("Enable ROI filtering (detect inside zones only)")
        self.roi_checkbox.setChecked(self.settings.roi_enabled)
        self.roi_checkbox.toggled.connect(self._on_roi_enabled_toggled)
        layout.addWidget(self.roi_checkbox)

        self.roi_draw_button = QPushButton("Draw ROI Zone (drag on video)")
        self.roi_draw_button.setCheckable(True)
        layout.addWidget(self.roi_draw_button)

        self.roi_clear_button = QPushButton("Clear All Zones")
        self.roi_clear_button.clicked.connect(self.roi_clear_requested.emit)
        layout.addWidget(self.roi_clear_button)

        return box

    def _build_ocr_group(self) -> QGroupBox:
        box = QGroupBox("OCR — Text Recognition")
        form = QFormLayout(box)

        self.ocr_checkbox = QCheckBox("Enable OCR (signs, labels, plates)")
        self.ocr_checkbox.setChecked(self.settings.ocr_enabled)
        self.ocr_checkbox.toggled.connect(self._on_ocr_toggled)
        form.addRow(self.ocr_checkbox)

        self.ocr_interval_spin = QSpinBox()
        self.ocr_interval_spin.setRange(1, 60)
        self.ocr_interval_spin.setValue(self.settings.ocr_every_n_frames)
        self.ocr_interval_spin.setToolTip("Run OCR every N frames (higher = less CPU/GPU load).")
        self.ocr_interval_spin.valueChanged.connect(self._on_ocr_interval_changed)
        form.addRow("Run every N frames", self.ocr_interval_spin)

        return box

    def _build_display_group(self) -> QGroupBox:
        box = QGroupBox("Overlay Display")
        layout = QVBoxLayout(box)

        self.show_labels_cb = QCheckBox("Show object labels")
        self.show_labels_cb.setChecked(self.settings.show_labels)
        self.show_labels_cb.toggled.connect(self._on_show_labels_toggled)

        self.show_conf_cb = QCheckBox("Show confidence percentage")
        self.show_conf_cb.setChecked(self.settings.show_confidence)
        self.show_conf_cb.toggled.connect(self._on_show_conf_toggled)

        self.show_ids_cb = QCheckBox("Show tracking IDs")
        self.show_ids_cb.setChecked(self.settings.show_track_ids)
        self.show_ids_cb.toggled.connect(self._on_show_ids_toggled)

        for cb in (self.show_labels_cb, self.show_conf_cb, self.show_ids_cb):
            layout.addWidget(cb)

        return box

    # -- handlers (mutate the shared settings object directly) --------------
    def _on_model_changed(self, key: str) -> None:
        self.settings.model_key = key
        self.model_changed.emit(key)

    def _on_conf_changed(self, value: float) -> None:
        self.settings.confidence_threshold = value

    def _on_iou_changed(self, value: float) -> None:
        self.settings.iou_threshold = value

    def _on_frame_skip_changed(self, value: int) -> None:
        self.settings.frame_skip = value

    def _on_half_toggled(self, checked: bool) -> None:
        self.settings.half_precision = checked

    def _on_tracking_toggled(self, checked: bool) -> None:
        self.settings.tracking_enabled = checked
        self.tracker_toggled.emit(checked)

    def _on_tracker_changed(self, key: str) -> None:
        self.settings.tracker_key = key

    def _on_roi_enabled_toggled(self, checked: bool) -> None:
        self.settings.roi_enabled = checked
        self.roi_toggled.emit(checked)

    def _on_ocr_toggled(self, checked: bool) -> None:
        self.settings.ocr_enabled = checked
        self.ocr_toggled.emit(checked)

    def _on_ocr_interval_changed(self, value: int) -> None:
        self.settings.ocr_every_n_frames = value

    def _on_show_labels_toggled(self, checked: bool) -> None:
        self.settings.show_labels = checked

    def _on_show_conf_toggled(self, checked: bool) -> None:
        self.settings.show_confidence = checked

    def _on_show_ids_toggled(self, checked: bool) -> None:
        self.settings.show_track_ids = checked

    def set_device_label(self, device: str) -> None:
        self.device_label.setText(f"Device: {device}")
