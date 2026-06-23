"""
VideoWidget: displays the live annotated frame and lets the user draw
ROI rectangles directly on top of it with the mouse.
"""

from __future__ import annotations

from typing import Callable, Optional

from PySide6.QtCore import QPoint, QRect, Qt, Signal
from PySide6.QtGui import QImage, QMouseEvent, QPainter, QPaintEvent, QPen, QPixmap
from PySide6.QtWidgets import QLabel, QSizePolicy


class VideoWidget(QLabel):
    """A QLabel that renders frames and supports interactive ROI drawing."""

    roi_drawn = Signal(int, int, int, int)  # x1, y1, x2, y2 in source-frame coords

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("VideoFrame")
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setMinimumSize(480, 320)
        self.setText("Camera feed will appear here.\nPress Start to begin detection.")

        self._roi_mode = False
        self._drag_start: Optional[QPoint] = None
        self._drag_current: Optional[QPoint] = None
        self._source_size: tuple[int, int] = (0, 0)
        self._displayed_pixmap_rect = QRect()
        self._current_pixmap: Optional[QPixmap] = None

    # -- public API -------------------------------------------------------
    def set_roi_mode(self, enabled: bool) -> None:
        self._roi_mode = enabled
        self.setCursor(Qt.CursorShape.CrossCursor if enabled else Qt.CursorShape.ArrowCursor)

    def update_frame(self, image: QImage) -> None:
        self._source_size = (image.width(), image.height())
        pixmap = QPixmap.fromImage(image).scaled(
            self.size(),
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        self._current_pixmap = pixmap
        self.setPixmap(pixmap)
        self._update_display_rect()

    def clear_frame(self) -> None:
        self._current_pixmap = None
        self.clear()
        self.setText("Camera feed will appear here.\nPress Start to begin detection.")

    # -- internal helpers ---------------------------------------------------
    def _update_display_rect(self) -> None:
        if self._current_pixmap is None:
            self._displayed_pixmap_rect = QRect()
            return
        pw, ph = self._current_pixmap.width(), self._current_pixmap.height()
        x = (self.width() - pw) // 2
        y = (self.height() - ph) // 2
        self._displayed_pixmap_rect = QRect(x, y, pw, ph)

    def _widget_to_source(self, point: QPoint) -> Optional[tuple[int, int]]:
        if self._displayed_pixmap_rect.isEmpty() or self._source_size == (0, 0):
            return None
        rect = self._displayed_pixmap_rect
        if not rect.contains(point):
            return None
        rel_x = (point.x() - rect.x()) / rect.width()
        rel_y = (point.y() - rect.y()) / rect.height()
        src_w, src_h = self._source_size
        return int(rel_x * src_w), int(rel_y * src_h)

    # -- mouse events for ROI drawing ---------------------------------------
    def mousePressEvent(self, event: QMouseEvent) -> None:
        if self._roi_mode and event.button() == Qt.MouseButton.LeftButton:
            self._drag_start = event.position().toPoint()
            self._drag_current = self._drag_start
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if self._roi_mode and self._drag_start is not None:
            self._drag_current = event.position().toPoint()
            self.update()
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if self._roi_mode and self._drag_start is not None and event.button() == Qt.MouseButton.LeftButton:
            start_src = self._widget_to_source(self._drag_start)
            end_src = self._widget_to_source(event.position().toPoint())
            if start_src and end_src:
                self.roi_drawn.emit(start_src[0], start_src[1], end_src[0], end_src[1])
            self._drag_start = None
            self._drag_current = None
            self.update()
        super().mouseReleaseEvent(event)

    def paintEvent(self, event: QPaintEvent) -> None:
        super().paintEvent(event)
        if self._roi_mode and self._drag_start is not None and self._drag_current is not None:
            painter = QPainter(self)
            pen = QPen(Qt.GlobalColor.yellow, 2, Qt.PenStyle.DashLine)
            painter.setPen(pen)
            rect = QRect(self._drag_start, self._drag_current).normalized()
            painter.drawRect(rect)
            painter.end()

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._update_display_rect()
