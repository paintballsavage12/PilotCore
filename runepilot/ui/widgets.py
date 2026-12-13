"""Reusable gaming-utility UI widgets and safety confirmation dialogs."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QVBoxLayout,
    QWidget,
)

from runepilot.ui.theme import PALETTE


class Card(QFrame):
    """Styled dark-purple surface card."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("Card")


class StatCard(Card):
    """Compact KPI card that honestly marks unavailable statistics."""

    def __init__(self, title: str, initial_value: str = "Unavailable", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(4)

        self.title_label = QLabel(title)
        self.title_label.setObjectName("CardTitle")
        self.value_label = QLabel(initial_value)
        self.value_label.setObjectName("StatValue")
        self.value_label.setWordWrap(True)
        self.sub_label = QLabel("")
        self.sub_label.setObjectName("PageSubtitle")
        self.sub_label.setWordWrap(True)

        layout.addWidget(self.title_label)
        layout.addWidget(self.value_label)
        layout.addWidget(self.sub_label)

    def set_value(self, value: str, subtitle: str = "", unavailable: bool = False, color: str | None = None) -> None:
        self.value_label.setText(value)
        self.value_label.setObjectName("StatUnavailable" if unavailable else "StatValue")
        if color:
            self.value_label.setStyleSheet(f"color: {color}; background: transparent;")
        else:
            self.value_label.setStyleSheet("")
        self.value_label.style().unpolish(self.value_label)
        self.value_label.style().polish(self.value_label)
        self.sub_label.setText(subtitle)


class StatusBadge(QLabel):
    """Color-coded status pill."""

    def __init__(self, text: str = "Idle", tone: str = "neutral", parent: QWidget | None = None) -> None:
        super().__init__(text, parent)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.set_status(text, tone)

    def set_status(self, text: str, tone: str = "neutral") -> None:
        self.setText(text)
        colors = {
            "success": ("#132A1C", PALETTE["success"]),
            "warning": ("#2B2214", PALETTE["warning"]),
            "error": ("#2C1418", PALETTE["error"]),
            "purple": ("#2A1B47", PALETTE["purple_secondary"]),
            "neutral": ("#1E1E28", PALETTE["text_secondary"]),
        }
        bg, fg = colors.get(tone, colors["neutral"])
        self.setStyleSheet(
            f"background-color: {bg}; color: {fg}; border: 1px solid {fg}; "
            f"border-radius: 10px; padding: 3px 10px; font-weight: 700; font-size: 11px;"
        )


def make_page_header(title: str, subtitle: str) -> QWidget:
    wrapper = QWidget()
    wrapper.setStyleSheet("background: transparent;")
    layout = QVBoxLayout(wrapper)
    layout.setContentsMargins(0, 0, 0, 8)
    layout.setSpacing(2)
    t = QLabel(title)
    t.setObjectName("PageTitle")
    s = QLabel(subtitle)
    s.setObjectName("PageSubtitle")
    s.setWordWrap(True)
    layout.addWidget(t)
    layout.addWidget(s)
    return wrapper


def confirm_destructive_action(parent: QWidget, title: str, message: str) -> bool:
    """Explicit confirmation dialog for destructive or high-impact operations."""
    box = QMessageBox(parent)
    box.setWindowTitle(title)
    box.setIcon(QMessageBox.Icon.Warning)
    box.setText(message)
    box.setStandardButtons(
        QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel
    )
    box.setDefaultButton(QMessageBox.StandardButton.Cancel)
    return box.exec() == QMessageBox.StandardButton.Yes
