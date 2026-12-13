"""Interactive visual Region & Point Picker dialog for the Server Calibration Wizard.

Captures the selected game window and lets the user click-and-drag a purple bounding
box (for UI regions / templates) or click a crosshair (for interaction points),
automatically converting scaled display coordinates back to exact window-relative pixels.
"""

from __future__ import annotations

from typing import Callable

import cv2
import numpy as np
from PySide6.QtCore import QPoint, QRect, Qt, Signal
from PySide6.QtGui import QColor, QImage, QMouseEvent, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from runepilot.core.models import Rect
from runepilot.ui.theme import PALETTE, STYLESHEET


class _InteractiveCanvas(QLabel):
    """Canvas widget rendering a captured game frame with drag-to-select rect or click-to-pick point."""

    selection_changed = Signal()

    def __init__(
        self,
        frame_bgr: np.ndarray,
        mode: str = "rect",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._mode = mode  # "rect" or "point"
        self._frame_w = 1
        self._frame_h = 1
        self._pixmap = QPixmap()
        self._display_rect = QRect()
        self._dragging = False
        self._start_pt: QPoint | None = None
        self._end_pt: QPoint | None = None
        self._selected_rect: Rect | None = None
        self._selected_point: tuple[int, int] | None = None

        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setMinimumSize(640, 420)
        self.setCursor(Qt.CursorShape.CrossCursor)
        self.setStyleSheet(
            f"background-color: {PALETTE['bg_main']}; border: 1px solid {PALETTE['border']}; border-radius: 8px;"
        )
        self.set_frame(frame_bgr)

    @property
    def selected_rect(self) -> Rect | None:
        return self._selected_rect

    @property
    def selected_point(self) -> tuple[int, int] | None:
        return self._selected_point

    def set_frame(self, frame_bgr: np.ndarray) -> None:
        rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
        h, w, ch = rgb.shape
        self._frame_w = w
        self._frame_h = h
        qimg = QImage(rgb.data, w, h, ch * w, QImage.Format.Format_RGB888).copy()
        self._pixmap = QPixmap.fromImage(qimg)
        self._selected_rect = None
        self._selected_point = None
        self._start_pt = None
        self._end_pt = None
        self.update()
        self.selection_changed.emit()

    def _compute_display_rect(self) -> QRect:
        if self._pixmap.isNull():
            return QRect()
        scaled = self._pixmap.size().scaled(
            self.width() - 8, self.height() - 8, Qt.AspectRatioMode.KeepAspectRatio
        )
        x = (self.width() - scaled.width()) // 2
        y = (self.height() - scaled.height()) // 2
        return QRect(x, y, scaled.width(), scaled.height())

    def _widget_to_frame(self, pt: QPoint) -> tuple[int, int]:
        dr = self._display_rect
        if dr.width() <= 0 or dr.height() <= 0:
            return (0, 0)
        clamped_x = max(dr.left(), min(dr.right(), pt.x()))
        clamped_y = max(dr.top(), min(dr.bottom(), pt.y()))
        fx = int(round((clamped_x - dr.left()) * (self._frame_w / dr.width())))
        fy = int(round((clamped_y - dr.top()) * (self._frame_h / dr.height())))
        return (
            max(0, min(self._frame_w - 1, fx)),
            max(0, min(self._frame_h - 1, fy)),
        )

    def _frame_to_widget(self, fx: int, fy: int) -> QPoint:
        dr = self._display_rect
        if self._frame_w <= 0 or self._frame_h <= 0:
            return QPoint(dr.left(), dr.top())
        wx = dr.left() + int(round(fx * (dr.width() / self._frame_w)))
        wy = dr.top() + int(round(fy * (dr.height() / self._frame_h)))
        return QPoint(wx, wy)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() != Qt.MouseButton.LeftButton:
            return
        self._display_rect = self._compute_display_rect()
        pos = event.position().toPoint()
        if self._mode == "point":
            self._selected_point = self._widget_to_frame(pos)
            self.update()
            self.selection_changed.emit()
            return

        self._dragging = True
        self._start_pt = pos
        self._end_pt = pos
        self._selected_rect = None
        self.update()

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if not self._dragging or self._mode != "rect" or self._start_pt is None:
            return
        self._end_pt = event.position().toPoint()
        self._update_rect_from_drag()
        self.update()
        self.selection_changed.emit()

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if event.button() != Qt.MouseButton.LeftButton or not self._dragging:
            return
        self._dragging = False
        self._end_pt = event.position().toPoint()
        self._update_rect_from_drag()
        self.update()
        self.selection_changed.emit()

    def _update_rect_from_drag(self) -> None:
        if self._start_pt is None or self._end_pt is None:
            return
        x1, y1 = self._widget_to_frame(self._start_pt)
        x2, y2 = self._widget_to_frame(self._end_pt)
        rx = min(x1, x2)
        ry = min(y1, y2)
        rw = abs(x2 - x1)
        rh = abs(y2 - y1)
        if rw >= 6 and rh >= 6:
            self._selected_rect = Rect(rx, ry, rw, rh)
        else:
            self._selected_rect = None

    def paintEvent(self, event) -> None:  # type: ignore[override]
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        self._display_rect = self._compute_display_rect()
        if not self._pixmap.isNull():
            painter.drawPixmap(self._display_rect, self._pixmap)

        if self._mode == "rect" and self._selected_rect is not None:
            r = self._selected_rect
            tl = self._frame_to_widget(r.x, r.y)
            br = self._frame_to_widget(r.right, r.bottom)
            qrect = QRect(tl, br).normalized()
            painter.fillRect(qrect, QColor(124, 58, 237, 55))
            painter.setPen(QPen(QColor(PALETTE["purple_secondary"]), 2))
            painter.drawRect(qrect)

        if self._mode == "point" and self._selected_point is not None:
            px, py = self._selected_point
            wp = self._frame_to_widget(px, py)
            painter.setPen(QPen(QColor(PALETTE["purple_secondary"]), 2))
            painter.drawLine(wp.x() - 12, wp.y(), wp.x() + 12, wp.y())
            painter.drawLine(wp.x(), wp.y() - 12, wp.x(), wp.y() + 12)
            painter.drawEllipse(wp, 6, 6)

        painter.end()


class VisualCalibrationPickerDialog(QDialog):
    """Modal picker dialog letting users visually drag a region or click a point on the game window."""

    def __init__(
        self,
        title: str,
        instruction: str,
        frame_bgr: np.ndarray,
        mode: str = "rect",
        recapture_cb: Callable[[], np.ndarray | None] | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._mode = mode
        self._recapture_cb = recapture_cb

        self.setWindowTitle(f"RunePilot – {title}")
        self.resize(920, 660)
        self.setStyleSheet(STYLESHEET)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(10)

        header = QLabel(title)
        header.setObjectName("PageTitle")
        sub = QLabel(instruction)
        sub.setObjectName("PageSubtitle")
        sub.setWordWrap(True)
        layout.addWidget(header)
        layout.addWidget(sub)

        self.canvas = _InteractiveCanvas(frame_bgr, mode=mode)
        layout.addWidget(self.canvas, stretch=1)

        footer = QHBoxLayout()
        self.coord_label = QLabel(
            "Click and drag a box over the target region."
            if mode == "rect"
            else "Click directly on the target interaction point."
        )
        self.coord_label.setObjectName("PageSubtitle")
        footer.addWidget(self.coord_label)
        footer.addStretch()

        if recapture_cb is not None:
            self.refresh_btn = QPushButton("Refresh Capture")
            self.refresh_btn.clicked.connect(self._recapture)
            footer.addWidget(self.refresh_btn)

        self.cancel_btn = QPushButton("Cancel")
        self.cancel_btn.clicked.connect(self.reject)
        self.confirm_btn = QPushButton(
            "Confirm Region" if mode == "rect" else "Confirm Point"
        )
        self.confirm_btn.setObjectName("SuccessButton")
        self.confirm_btn.setEnabled(False)
        self.confirm_btn.clicked.connect(self.accept)

        footer.addWidget(self.cancel_btn)
        footer.addWidget(self.confirm_btn)
        layout.addLayout(footer)

        self.canvas.selection_changed.connect(self._on_selection_changed)

    def _recapture(self) -> None:
        if self._recapture_cb is None:
            return
        new_frame = self._recapture_cb()
        if new_frame is not None:
            self.canvas.set_frame(new_frame)

    def _on_selection_changed(self) -> None:
        if self._mode == "rect":
            r = self.canvas.selected_rect
            if r is not None:
                self.coord_label.setText(
                    f"Selected Region: X={r.x}, Y={r.y}, Width={r.width}, Height={r.height}"
                )
                self.confirm_btn.setEnabled(True)
            else:
                self.coord_label.setText("Click and drag a box (at least 6x6 pixels) over the target region.")
                self.confirm_btn.setEnabled(False)
        else:
            pt = self.canvas.selected_point
            if pt is not None:
                self.coord_label.setText(f"Selected Point: X={pt[0]}, Y={pt[1]}")
                self.confirm_btn.setEnabled(True)
            else:
                self.coord_label.setText("Click directly on the target interaction point.")
                self.confirm_btn.setEnabled(False)

    @property
    def selected_rect(self) -> Rect | None:
        return self.canvas.selected_rect

    @property
    def selected_point(self) -> tuple[int, int] | None:
        return self.canvas.selected_point
