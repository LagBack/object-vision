"""LogPanel: live-scrolling table of detection events with JSON export."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFileDialog,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)


class LogPanel(QWidget):
    MAX_ROWS = 500  # cap rows rendered in the UI table (full log kept by DetectionLogger)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        layout = QVBoxLayout(self)

        header_row = QHBoxLayout()
        title = QLabel("DETECTION LOG")
        title.setObjectName("SectionTitle")
        header_row.addWidget(title)
        header_row.addStretch()
        self.export_button = QPushButton("Export JSON")
        self.clear_button = QPushButton("Clear")
        header_row.addWidget(self.clear_button)
        header_row.addWidget(self.export_button)
        layout.addLayout(header_row)

        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["Time", "Object", "Confidence", "Track ID"])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        layout.addWidget(self.table)

        self.export_button.clicked.connect(self._on_export_clicked)
        self.clear_button.clicked.connect(self.clear_table)

        self._export_callback = None

    def set_export_callback(self, callback) -> None:
        self._export_callback = callback

    def add_entry(self, timestamp: str, object_name: str, confidence: float, track_id) -> None:
        row = 0
        self.table.insertRow(row)
        self.table.setItem(row, 0, QTableWidgetItem(timestamp))
        self.table.setItem(row, 1, QTableWidgetItem(object_name))
        self.table.setItem(row, 2, QTableWidgetItem(f"{confidence * 100:.1f}%"))
        self.table.setItem(row, 3, QTableWidgetItem(str(track_id) if track_id is not None else "-"))
        if self.table.rowCount() > self.MAX_ROWS:
            self.table.removeRow(self.table.rowCount() - 1)

    def clear_table(self) -> None:
        self.table.setRowCount(0)

    def _on_export_clicked(self) -> None:
        path, _ = QFileDialog.getSaveFileName(self, "Export Detection Log", "detection_log.json", "JSON Files (*.json)")
        if path and self._export_callback:
            self._export_callback(path)
