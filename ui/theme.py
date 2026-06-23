"""Dark theme stylesheet for a polished, commercial look."""

DARK_STYLESHEET = """
QWidget {
    background-color: #14161a;
    color: #e6e6e6;
    font-family: "Segoe UI", "Inter", sans-serif;
    font-size: 13px;
}

QMainWindow {
    background-color: #0f1114;
}

#TopBar {
    background-color: #1a1d22;
    border-bottom: 1px solid #2a2e35;
}

#SideDock {
    background-color: #181a1f;
    border-left: 1px solid #2a2e35;
}

#VideoFrame {
    background-color: #000000;
    border: 1px solid #2a2e35;
    border-radius: 6px;
}

QLabel#StatusBadge {
    border-radius: 8px;
    padding: 3px 10px;
    font-weight: 600;
}

QLabel#SectionTitle {
    color: #ffb240;
    font-weight: 700;
    font-size: 13px;
    padding-top: 6px;
}

QLabel#MetricValue {
    font-size: 20px;
    font-weight: 700;
    color: #ffffff;
}

QLabel#MetricLabel {
    color: #8d939e;
    font-size: 11px;
    text-transform: uppercase;
}

QPushButton {
    background-color: #23262d;
    border: 1px solid #34373f;
    border-radius: 6px;
    padding: 7px 16px;
    color: #e6e6e6;
}
QPushButton:hover {
    background-color: #2b2f37;
    border-color: #ffb240;
}
QPushButton:pressed {
    background-color: #1c1f25;
}
QPushButton:disabled {
    color: #595c63;
    border-color: #262931;
}

QPushButton#StartButton {
    background-color: #1f7a4d;
    border: 1px solid #239a60;
    font-weight: 600;
}
QPushButton#StartButton:hover { background-color: #25925d; }

QPushButton#StopButton {
    background-color: #7a2424;
    border: 1px solid #9a2e2e;
    font-weight: 600;
}
QPushButton#StopButton:hover { background-color: #922c2c; }

QComboBox, QSpinBox, QDoubleSpinBox {
    background-color: #1d2025;
    border: 1px solid #34373f;
    border-radius: 5px;
    padding: 5px 8px;
}
QComboBox::drop-down { border: none; width: 20px; }
QComboBox QAbstractItemView {
    background-color: #1d2025;
    selection-background-color: #ffb240;
    selection-color: #14161a;
    border: 1px solid #34373f;
}

QCheckBox { spacing: 8px; }
QCheckBox::indicator {
    width: 16px; height: 16px;
    border-radius: 4px;
    border: 1px solid #44474f;
    background-color: #1d2025;
}
QCheckBox::indicator:checked {
    background-color: #ffb240;
    border-color: #ffb240;
}

QSlider::groove:horizontal {
    height: 4px;
    background: #2a2e35;
    border-radius: 2px;
}
QSlider::handle:horizontal {
    background: #ffb240;
    width: 14px;
    margin: -6px 0;
    border-radius: 7px;
}

QTabWidget::pane {
    border: 1px solid #2a2e35;
    border-radius: 6px;
    top: -1px;
}
QTabBar::tab {
    background: #1a1d22;
    padding: 8px 14px;
    color: #9aa0aa;
    border: none;
}
QTabBar::tab:selected {
    color: #ffb240;
    border-bottom: 2px solid #ffb240;
}

QTableWidget {
    background-color: #14161a;
    gridline-color: #23262d;
    border: 1px solid #2a2e35;
    border-radius: 6px;
}
QHeaderView::section {
    background-color: #1d2025;
    color: #9aa0aa;
    padding: 6px;
    border: none;
}

QScrollBar:vertical {
    background: #14161a;
    width: 10px;
}
QScrollBar::handle:vertical {
    background: #34373f;
    border-radius: 5px;
    min-height: 24px;
}
QScrollBar::handle:vertical:hover { background: #44474f; }

QStatusBar { background-color: #1a1d22; border-top: 1px solid #2a2e35; }

QTextEdit, QListWidget {
    background-color: #14161a;
    border: 1px solid #2a2e35;
    border-radius: 6px;
}
"""

ACCENT_HEX = "#ffb240"
GREEN_HEX = "#25c281"
RED_HEX = "#e15555"
