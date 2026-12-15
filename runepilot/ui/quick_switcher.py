"""Persistent floating always-on-top Quick Switcher pill for swapping between PilotCore, RustPilot, and RunePilot."""

from __future__ import annotations

from typing import Callable

from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QMouseEvent
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QWidget


class QuickSwitcherBar(QWidget):
    """Draggable always-on-top bar that stays visible over RustPilot so users can swap back anytime."""

    def __init__(
        self,
        on_open_hub: Callable[[], None],
        on_open_rustpilot: Callable[[], None],
        on_open_runepilot: Callable[[], None],
        on_dismissed: Callable[[], None] | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._drag_offset: QPoint | None = None
        self._user_moved = False
        self._on_dismissed = on_dismissed

        self.setWindowTitle("PilotCore Switcher")
        # IMPORTANT: Do NOT use Qt.WindowType.Tool on Windows — Tool windows auto-hide
        # whenever the main PilotCore window is hidden. Using Window + WindowStaysOnTopHint
        # keeps the switcher reliably visible while RustPilot is in the foreground.
        self.setWindowFlags(
            Qt.WindowType.Window
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)

        outer = QHBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)

        pill = QFrame()
        pill.setStyleSheet(
            "QFrame { background-color: rgba(15, 14, 22, 245); border: 1px solid #9333EA; "
            "border-radius: 16px; }"
        )
        row = QHBoxLayout(pill)
        row.setContentsMargins(10, 5, 10, 5)
        row.setSpacing(6)

        grip = QLabel("⋮⋮")
        grip.setToolTip("Drag to move switcher bar")
        grip.setStyleSheet("color: #6B7280; font-size: 13px; background: transparent; border: none;")
        row.addWidget(grip)

        self.hub_btn = QPushButton("← PilotCore")
        self.hub_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.hub_btn.setStyleSheet(
            "QPushButton { background: #1E1B2E; color: #F3F4F6; border: 1px solid #3F375E; "
            "border-radius: 10px; padding: 4px 11px; font-size: 12px; font-weight: 700; }"
            "QPushButton:hover { background: #2D2647; color: #FFFFFF; }"
        )
        self.hub_btn.clicked.connect(on_open_hub)
        row.addWidget(self.hub_btn)

        self.rust_btn = QPushButton("RustPilot")
        self.rust_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.rust_btn.setStyleSheet(
            "QPushButton { background: #EA580C; color: #FFFFFF; border: none; "
            "border-radius: 10px; padding: 4px 11px; font-size: 12px; font-weight: 700; }"
            "QPushButton:hover { background: #F97316; }"
        )
        self.rust_btn.clicked.connect(on_open_rustpilot)
        row.addWidget(self.rust_btn)

        self.rune_btn = QPushButton("Switch to RunePilot")
        self.rune_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.rune_btn.setStyleSheet(
            "QPushButton { background: #7C3AED; color: #FFFFFF; border: none; "
            "border-radius: 10px; padding: 4px 12px; font-size: 12px; font-weight: 700; }"
            "QPushButton:hover { background: #9333EA; }"
        )
        self.rune_btn.clicked.connect(on_open_runepilot)
        row.addWidget(self.rune_btn)

        self.hide_btn = QPushButton("×")
        self.hide_btn.setToolTip("Hide switcher bar")
        self.hide_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.hide_btn.setFixedSize(22, 22)
        self.hide_btn.setStyleSheet(
            "QPushButton { background: transparent; color: #9CA3AF; border: none; font-size: 15px; font-weight: 700; }"
            "QPushButton:hover { color: #FFFFFF; }"
        )
        self.hide_btn.clicked.connect(self._handle_dismiss)
        row.addWidget(self.hide_btn)

        outer.addWidget(pill)
        self.adjustSize()

    def _handle_dismiss(self) -> None:
        self.hide()
        if self._on_dismissed is not None:
            self._on_dismissed()

    def position_top_center(self) -> None:
        screen = self.screen()
        if screen is not None:
            geo = screen.availableGeometry()
            x = geo.x() + (geo.width() - self.width()) // 2
            y = geo.y() + 10
            self.move(x, y)

    def snap_to_window_rect(self, left: int, top: int, right: int, _bottom: int) -> None:
        """Align the switcher pill right over the top-center of RustPilot unless the user dragged it."""
        if self._user_moved:
            return
        self.adjustSize()
        x = left + max(12, ((right - left) - self.width()) // 2)
        y = max(4, top + 6)
        self.move(x, y)

    def reset_position_tracking(self) -> None:
        self._user_moved = False

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_offset = event.globalPosition().toPoint() - self.frameGeometry().topLeft()

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if self._drag_offset is not None and event.buttons() & Qt.MouseButton.LeftButton:
            self._user_moved = True
            self.move(event.globalPosition().toPoint() - self._drag_offset)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        self._drag_offset = None
