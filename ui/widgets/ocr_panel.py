"""OCRPanel: displays recognized text from the live feed."""

from __future__ import annotations

from PySide6.QtWidgets import QLabel, QListWidget, QListWidgetItem, QVBoxLayout, QWidget


class OCRPanel(QWidget):
    MAX_ITEMS = 200

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        layout = QVBoxLayout(self)

        title = QLabel("OCR — TEXT RECOGNITION")
        title.setObjectName("SectionTitle")
        layout.addWidget(title)

        self.hint_label = QLabel(
            "Enable OCR in Settings to read signs, labels, packaging and plates from the live feed."
        )
        self.hint_label.setWordWrap(True)
        self.hint_label.setStyleSheet("color: #8d939e;")
        layout.addWidget(self.hint_label)

        self.list_widget = QListWidget()
        layout.addWidget(self.list_widget)

    def add_results(self, results: list[tuple[str, float]]) -> None:
        for text, conf in results:
            item = QListWidgetItem(f"{text}   ({conf * 100:.0f}%)")
            self.list_widget.insertItem(0, item)
        while self.list_widget.count() > self.MAX_ITEMS:
            self.list_widget.takeItem(self.list_widget.count() - 1)

    def set_status(self, message: str) -> None:
        self.hint_label.setText(message)

    def clear(self) -> None:
        self.list_widget.clear()
