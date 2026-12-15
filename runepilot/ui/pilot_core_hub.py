"""Pilot Core main launcher screen combining RustPilot and RunePilot."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Callable

from PySide6.QtCore import QRect, Qt, QThread, Signal
from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from runepilot.core.rustpilot_manager import RustPilotManager
from runepilot.version import __version__


def _pilot_core_assets_dir() -> Path:
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        meipass_dir = Path(getattr(sys, "_MEIPASS")) / "runepilot" / "assets" / "pilot_core"
        if meipass_dir.exists():
            return meipass_dir
    return Path(__file__).resolve().parent.parent / "assets" / "pilot_core"


class _RustPilotDownloadWorker(QThread):
    progress = Signal(int, int)
    finished_ok = Signal(str, str)  # path, tag
    failed = Signal(str)

    def __init__(self, manager: RustPilotManager, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._manager = manager

    def run(self) -> None:
        try:
            exe_path, tag = self._manager.download_latest(
                progress_cb=lambda done, total: self.progress.emit(done, total)
            )
            self.finished_ok.emit(str(exe_path), tag)
        except Exception as exc:
            self.failed.emit(str(exc))


class _HeroBanner(QWidget):
    """Full-width panoramic Pilot Core hero banner."""

    def __init__(self, image_path: Path, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._pixmap = QPixmap(str(image_path)) if image_path.exists() else QPixmap()
        self.setMinimumHeight(185)
        self.setMaximumHeight(235)

    def paintEvent(self, event) -> None:  # type: ignore[override]
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        rect = self.rect()
        painter.fillRect(rect, QColor("#12101A"))

        if not self._pixmap.isNull():
            scaled = self._pixmap.scaled(
                rect.size(),
                Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                Qt.TransformationMode.SmoothTransformation,
            )
            sx = max(0, (scaled.width() - rect.width()) // 2)
            sy = max(0, (scaled.height() - rect.height()) // 2)
            painter.drawPixmap(rect, scaled, QRect(sx, sy, rect.width(), rect.height()))
        else:
            painter.setPen(QColor("#FFFFFF"))
            painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, "PILOT CORE")

        # Subtle bottom edge border
        painter.setPen(QPen(QColor("#2A263A"), 1))
        painter.drawLine(0, rect.height() - 1, rect.width(), rect.height() - 1)
        painter.end()


class _AppLaunchCard(QFrame):
    """Artwork-backed launch card matching the Pilot Core mockup."""

    def __init__(
        self,
        title: str,
        button_text: str,
        art_path: Path,
        btn_grad_top: str,
        btn_grad_bottom: str,
        btn_hover_top: str,
        btn_hover_bottom: str,
        accent_border: str,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._pixmap = QPixmap(str(art_path)) if art_path.exists() else QPixmap()
        self._accent_border = accent_border
        self._hovered = False
        self.setMouseTracking(True)
        self.setMinimumHeight(340)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 20, 28, 26)
        layout.setSpacing(12)

        # Top status pill (hidden unless active/downloading)
        top_row = QHBoxLayout()
        top_row.addStretch()
        self.status_pill = QLabel("")
        self.status_pill.setVisible(False)
        self.status_pill.setStyleSheet(
            "background-color: rgba(15, 15, 22, 210); color: #E2E8F0; "
            "border: 1px solid #3B3552; border-radius: 10px; padding: 3px 10px; "
            "font-size: 11px; font-weight: 600;"
        )
        top_row.addWidget(self.status_pill)
        layout.addLayout(top_row)

        layout.addStretch(1)

        self.title_label = QLabel(title)
        self.title_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.title_label.setStyleSheet(
            "color: #FFFFFF; font-size: 30px; font-weight: 800; "
            "letter-spacing: 0.4px; background: transparent;"
        )
        layout.addWidget(self.title_label)

        btn_row = QHBoxLayout()
        btn_row.addStretch()
        self.launch_btn = QPushButton(button_text)
        self.launch_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.launch_btn.setFixedSize(290, 48)
        self.launch_btn.setStyleSheet(
            f"""
            QPushButton {{
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                    stop:0 {btn_grad_top}, stop:1 {btn_grad_bottom});
                color: #FFFFFF;
                border: 1px solid rgba(255, 255, 255, 38);
                border-radius: 10px;
                font-size: 16px;
                font-weight: 700;
            }}
            QPushButton:hover {{
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                    stop:0 {btn_hover_top}, stop:1 {btn_hover_bottom});
            }}
            QPushButton:disabled {{
                background: #2C293A;
                color: #9CA3AF;
            }}
            """
        )
        btn_row.addWidget(self.launch_btn)
        btn_row.addStretch()
        layout.addLayout(btn_row)

    def set_status(self, text: str | None) -> None:
        if text:
            self.status_pill.setText(text)
            self.status_pill.setVisible(True)
        else:
            self.status_pill.setVisible(False)

    def enterEvent(self, event) -> None:  # type: ignore[override]
        self._hovered = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:  # type: ignore[override]
        self._hovered = False
        self.update()
        super().leaveEvent(event)

    def paintEvent(self, event) -> None:  # type: ignore[override]
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)

        rect = self.rect().adjusted(1, 1, -1, -1)
        path = QPainterPath()
        path.addRoundedRect(rect, 14, 14)
        painter.setClipPath(path)

        painter.fillRect(rect, QColor("#121218"))

        if not self._pixmap.isNull():
            # Draw artwork across the top 78% of the card with aspect-fill
            art_h = int(rect.height() * 0.80)
            art_rect = QRect(rect.x(), rect.y(), rect.width(), art_h)
            scaled = self._pixmap.scaled(
                art_rect.size(),
                Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                Qt.TransformationMode.SmoothTransformation,
            )
            sx = max(0, (scaled.width() - art_rect.width()) // 2)
            sy = max(0, (scaled.height() - art_rect.height()) // 2)
            painter.drawPixmap(
                art_rect, scaled, QRect(sx, sy, art_rect.width(), art_rect.height())
            )

            # Smooth dark gradient vignette fading seamlessly into the lower dark panel
            grad = QLinearGradient(0, rect.y() + art_h * 0.42, 0, rect.y() + art_h + 18)
            grad.setColorAt(0.0, QColor(18, 18, 24, 0))
            grad.setColorAt(0.65, QColor(18, 18, 24, 215))
            grad.setColorAt(1.0, QColor(18, 18, 24, 255))
            painter.fillRect(
                QRect(rect.x(), rect.y() + int(art_h * 0.40), rect.width(), rect.height()),
                grad,
            )

        painter.setClipping(False)
        border_color = QColor(self._accent_border if self._hovered else "#2C283B")
        painter.setPen(QPen(border_color, 1.5 if self._hovered else 1.0))
        painter.drawRoundedRect(rect, 14, 14)
        painter.end()


class PilotCoreHubPage(QWidget):
    """Unified Pilot Core main menu letting users switch between RustPilot and RunePilot."""

    def __init__(
        self,
        rustpilot_manager: RustPilotManager,
        on_launch_runepilot: Callable[[], None],
        on_open_settings: Callable[[], None],
        on_check_updates: Callable[[], None],
        on_open_tutorial: Callable[[], None],
        on_rustpilot_launched: Callable[[], None] | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._rustpilot = rustpilot_manager
        self._on_launch_runepilot = on_launch_runepilot
        self._on_open_settings = on_open_settings
        self._on_check_updates = on_check_updates
        self._on_open_tutorial = on_open_tutorial
        self._on_rustpilot_launched = on_rustpilot_launched
        self._download_worker: _RustPilotDownloadWorker | None = None

        assets = _pilot_core_assets_dir()
        self.setStyleSheet("background-color: #0D0D12;")

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # Top header bar: [Logo | Pilot Core]   [Tutorial] [Settings gear]
        topbar = QFrame()
        topbar.setFixedHeight(48)
        topbar.setStyleSheet(
            "background-color: #0B0B10; border-bottom: 1px solid #221E30;"
        )
        tb = QHBoxLayout(topbar)
        tb.setContentsMargins(16, 0, 16, 0)
        tb.setSpacing(10)

        icon_lbl = QLabel()
        icon_lbl.setStyleSheet("background: transparent; border: none;")
        icon_path = assets / "pilot_core_icon.png"
        if icon_path.exists():
            icon_lbl.setPixmap(
                QPixmap(str(icon_path)).scaledToHeight(
                    24, Qt.TransformationMode.SmoothTransformation
                )
            )
        tb.addWidget(icon_lbl)

        sep = QLabel("|")
        sep.setStyleSheet("color: #3E3A52; font-size: 15px; background: transparent; border: none;")
        tb.addWidget(sep)

        title_lbl = QLabel("Pilot Core")
        title_lbl.setStyleSheet(
            "color: #F3F4F6; font-size: 15px; font-weight: 700; background: transparent; border: none;"
        )
        tb.addWidget(title_lbl)
        tb.addStretch()

        self.tutorial_btn = QPushButton("Tutorial")
        self.tutorial_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.tutorial_btn.setStyleSheet(
            "QPushButton { background: transparent; color: #A1A1AA; border: 1px solid #2B273B; "
            "border-radius: 6px; padding: 4px 12px; font-size: 12px; font-weight: 600; }"
            "QPushButton:hover { color: #FFFFFF; border-color: #7C3AED; }"
        )
        self.tutorial_btn.clicked.connect(self._on_open_tutorial)
        tb.addWidget(self.tutorial_btn)

        self.settings_btn = QPushButton("Settings")
        self.settings_btn.setToolTip("Open Pilot Core & RunePilot Settings")
        self.settings_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.settings_btn.setStyleSheet(
            "QPushButton { background: transparent; color: #A1A1AA; border: 1px solid #2B273B; "
            "border-radius: 6px; padding: 4px 12px; font-size: 12px; font-weight: 600; }"
            "QPushButton:hover { color: #FFFFFF; border-color: #7C3AED; }"
        )
        self.settings_btn.clicked.connect(self._on_open_settings)
        tb.addWidget(self.settings_btn)
        root.addWidget(topbar)

        # Panoramic Hero Banner
        self.hero_banner = _HeroBanner(assets / "hero_banner.png")
        root.addWidget(self.hero_banner)

        # Center Cards Row
        cards_wrap = QWidget()
        cards_wrap.setStyleSheet("background-color: #0D0D12;")
        cards_layout = QHBoxLayout(cards_wrap)
        cards_layout.setContentsMargins(18, 16, 18, 14)
        cards_layout.setSpacing(16)

        self.rust_card = _AppLaunchCard(
            title="RustPilot",
            button_text="Launch RustPilot",
            art_path=assets / "rustpilot_art.png",
            btn_grad_top="#F97316",
            btn_grad_bottom="#C2410C",
            btn_hover_top="#FB923C",
            btn_hover_bottom="#EA580C",
            accent_border="#EA580C",
        )
        self.rune_card = _AppLaunchCard(
            title="RunePilot",
            button_text="Launch RunePilot",
            art_path=assets / "runepilot_art.png",
            btn_grad_top="#9333EA",
            btn_grad_bottom="#6D28D9",
            btn_hover_top="#A855F7",
            btn_hover_bottom="#7C3AED",
            accent_border="#9333EA",
        )

        self.rust_card.launch_btn.clicked.connect(self._handle_launch_rustpilot)
        self.rune_card.launch_btn.clicked.connect(self._on_launch_runepilot)

        cards_layout.addWidget(self.rust_card, stretch=1)
        cards_layout.addWidget(self.rune_card, stretch=1)
        root.addWidget(cards_wrap, stretch=1)

        # Footer Bar: [↻ Check for updates]        [Changelog | Discord]
        footer = QFrame()
        footer.setFixedHeight(46)
        footer.setStyleSheet(
            "background-color: #0B0B10; border-top: 1px solid #221E30;"
        )
        fb = QHBoxLayout(footer)
        fb.setContentsMargins(18, 0, 18, 0)
        fb.setSpacing(12)

        link_style = (
            "QPushButton { background: transparent; color: #C4C4CC; border: none; "
            "font-size: 13px; font-weight: 500; padding: 4px 6px; }"
            "QPushButton:hover { color: #FFFFFF; }"
        )

        self.updates_btn = QPushButton("↻  Check for updates")
        self.updates_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.updates_btn.setStyleSheet(link_style)
        self.updates_btn.clicked.connect(self._on_check_updates)
        fb.addWidget(self.updates_btn)

        fb.addStretch()

        self.changelog_btn = QPushButton("Changelog")
        self.changelog_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.changelog_btn.setStyleSheet(link_style)
        self.changelog_btn.clicked.connect(self._show_changelog)
        fb.addWidget(self.changelog_btn)

        fsep = QLabel("|")
        fsep.setStyleSheet("color: #363248; background: transparent; border: none;")
        fb.addWidget(fsep)

        self.discord_btn = QPushButton("Discord")
        self.discord_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.discord_btn.setStyleSheet(link_style)
        self.discord_btn.clicked.connect(self._show_discord_info)
        fb.addWidget(self.discord_btn)

        root.addWidget(footer)
        self.refresh_status()

    def refresh_status(self) -> None:
        if self._download_worker is not None and self._download_worker.isRunning():
            return
        if self._rustpilot.is_running():
            self.rust_card.set_status("● Running")
            self.rust_card.launch_btn.setText("Focus RustPilot")
        elif self._rustpilot.find_executable() is not None:
            self.rust_card.set_status("Ready")
            self.rust_card.launch_btn.setText("Launch RustPilot")
        else:
            self.rust_card.set_status("Auto-download on launch")
            self.rust_card.launch_btn.setText("Launch RustPilot")

        self.rune_card.set_status(f"v{__version__} Ready")

    def launch_or_focus_rustpilot(self) -> None:
        """Public trigger to launch, auto-download, or focus RustPilot from Hub or Switcher."""
        self._handle_launch_rustpilot()

    def _handle_launch_rustpilot(self) -> None:
        if self._rustpilot.is_running() or self._rustpilot.find_executable() is not None:
            ok, msg = self._rustpilot.launch()
            if not ok:
                QMessageBox.information(self, "RustPilot", msg)
            elif self._on_rustpilot_launched is not None:
                self._on_rustpilot_launched()
            self.refresh_status()
            return

        # Auto-download latest RustPilot.exe from GitHub Releases on first launch
        self.rust_card.launch_btn.setEnabled(False)
        self.rust_card.launch_btn.setText("Downloading RustPilot...")
        self.rust_card.set_status("Fetching latest release...")
        self._download_worker = _RustPilotDownloadWorker(self._rustpilot, parent=self)
        self._download_worker.progress.connect(self._on_download_progress)
        self._download_worker.finished_ok.connect(self._on_download_finished)
        self._download_worker.failed.connect(self._on_download_failed)
        self._download_worker.start()

    def _on_download_progress(self, done: int, total: int) -> None:
        if total > 0:
            pct = int(done * 100 / total)
            self.rust_card.set_status(f"Downloading... {pct}%")
        else:
            mb = done / (1024 * 1024)
            self.rust_card.set_status(f"Downloading... {mb:.1f} MB")

    def _on_download_finished(self, exe_path: str, tag: str) -> None:
        self.rust_card.launch_btn.setEnabled(True)
        self.rust_card.set_status(f"Installed {tag}")
        ok, msg = self._rustpilot.launch(Path(exe_path))
        if not ok:
            QMessageBox.information(self, "RustPilot Downloaded", f"Downloaded RustPilot {tag}.\n\n{msg}")
        elif self._on_rustpilot_launched is not None:
            self._on_rustpilot_launched()
        self.refresh_status()

    def _on_download_failed(self, err: str) -> None:
        self.rust_card.launch_btn.setEnabled(True)
        self.refresh_status()
        QMessageBox.warning(
            self,
            "RustPilot Download Failed",
            f"Could not download RustPilot.exe from GitHub Releases:\n{err}",
        )

    def _show_changelog(self) -> None:
        QMessageBox.information(
            self,
            f"Pilot Core v{__version__} Changelog",
            (
                f"Pilot Core v{__version__}\n"
                "• Unified Pilot Core launcher screen combining RustPilot and RunePilot\n"
                "• Auto-downloads & launches the latest RustPilot.exe from Rust-TC-Studio Releases\n"
                "• One-click switching between Pilot Core hub and RunePilot workspace\n\n"
                "v1.2.0\n"
                "• Added 7-step interactive Getting Started tutorial with Skip button\n\n"
                "v1.1.0\n"
                "• Added one-click Select on Screen & Pick Point visual calibration pickers"
            ),
        )

    def _show_discord_info(self) -> None:
        QMessageBox.information(
            self,
            "Pilot Core Community",
            "No Discord invite URL has been configured yet. You can add your community link anytime in a future update.",
        )
