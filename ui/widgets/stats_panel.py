"""StatsPanel: live session metrics (FPS, totals, runtime, confidence)."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QGridLayout, QLabel, QVBoxLayout, QWidget

from utils.helpers import format_runtime


class _Metric(QFrame):
    def __init__(self, label: str) -> None:
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 10, 12, 10)
        layout.setSpacing(2)
        self.value_label = QLabel("--")
        self.value_label.setObjectName("MetricValue")
        caption = QLabel(label)
        caption.setObjectName("MetricLabel")
        layout.addWidget(self.value_label)
        layout.addWidget(caption)
        self.setStyleSheet(
            "QFrame { background-color: #1a1d22; border: 1px solid #2a2e35; border-radius: 8px; }"
        )

    def set_value(self, value: str) -> None:
        self.value_label.setText(value)


class StatsPanel(QWidget):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        layout = QGridLayout(self)
        layout.setSpacing(10)

        title = QLabel("SESSION STATISTICS")
        title.setObjectName("SectionTitle")
        layout.addWidget(title, 0, 0, 1, 2)

        self.fps_metric = _Metric("Current FPS")
        self.detections_metric = _Metric("Total Detections")
        self.active_metric = _Metric("Active Tracked Objects")
        self.confidence_metric = _Metric("Avg. Confidence")
        self.runtime_metric = _Metric("Runtime")
        self.unique_metric = _Metric("Unique Objects Seen")

        layout.addWidget(self.fps_metric, 1, 0)
        layout.addWidget(self.detections_metric, 1, 1)
        layout.addWidget(self.active_metric, 2, 0)
        layout.addWidget(self.confidence_metric, 2, 1)
        layout.addWidget(self.runtime_metric, 3, 0)
        layout.addWidget(self.unique_metric, 3, 1)
        layout.setRowStretch(4, 1)

    def update_stats(self, stats: dict, unique_count: int = 0) -> None:
        self.fps_metric.set_value(f"{stats.get('fps', 0):.1f}")
        self.detections_metric.set_value(str(stats.get("total_detections", 0)))
        self.active_metric.set_value(str(stats.get("active_tracked", 0)))
        self.confidence_metric.set_value(f"{stats.get('average_confidence', 0) * 100:.1f}%")
        self.runtime_metric.set_value(format_runtime(stats.get("runtime", 0)))
        self.unique_metric.set_value(str(unique_count))

    def reset(self) -> None:
        for m in (
            self.fps_metric,
            self.detections_metric,
            self.active_metric,
            self.confidence_metric,
            self.runtime_metric,
            self.unique_metric,
        ):
            m.set_value("--")
