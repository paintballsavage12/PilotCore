"""Activity Logs page: filterable live log viewer, export, and confirmed clear."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from runepilot.core.activity_logger import ActivityEntry, ActivityLogger
from runepilot.ui.widgets import Card, confirm_destructive_action, make_page_header


class ActivityLogsPage(QWidget):
    """Displays detailed activity, safety, and error logs."""

    def __init__(self, logger: ActivityLogger, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._logger = logger

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(12)

        layout.addWidget(
            make_page_header(
                "Activity Logs",
                f"Detailed operational and error logs saved to {logger.log_file_path}",
            )
        )

        bar_card = Card()
        bar = QHBoxLayout(bar_card)
        bar.setContentsMargins(14, 10, 14, 10)
        bar.addWidget(QLabel("Level Filter:"))
        self.level_combo = QComboBox()
        self.level_combo.addItems(["ALL", "INFO", "SUCCESS", "WARNING", "ERROR"])
        self.export_btn = QPushButton("Export Logs")
        self.export_btn.setObjectName("PrimaryButton")
        self.clear_btn = QPushButton("Clear View")
        self.clear_btn.setObjectName("DangerButton")
        bar.addWidget(self.level_combo)
        bar.addStretch()
        bar.addWidget(self.export_btn)
        bar.addWidget(self.clear_btn)
        layout.addWidget(bar_card)

        list_card = Card()
        list_layout = QVBoxLayout(list_card)
        list_layout.setContentsMargins(14, 14, 14, 14)
        self.log_list = QListWidget()
        list_layout.addWidget(self.log_list)
        layout.addWidget(list_card, stretch=1)

        self.level_combo.currentTextChanged.connect(self.refresh)
        self.export_btn.clicked.connect(self._export_logs)
        self.clear_btn.clicked.connect(self._clear_logs)
        self.refresh()

    def refresh(self) -> None:
        level = self.level_combo.currentText()
        self.log_list.clear()
        for entry in self._logger.recent(limit=500, level=level):
            self.append_entry(entry)

    def append_entry(self, entry: ActivityEntry) -> None:
        filt = self.level_combo.currentText()
        if filt != "ALL" and entry.level != filt:
            return
        self.log_list.addItem(
            QListWidgetItem(
                f"[{entry.timestamp}] [{entry.level}] [{entry.category}] {entry.message}"
            )
        )
        self.log_list.scrollToBottom()

    def _export_logs(self) -> None:
        path, _ = QFileDialog.getSaveFileName(
            self, "Export Activity Logs", "runepilot-logs.txt", "Text Files (*.txt)"
        )
        if not path:
            return
        self._logger.export_text(Path(path))
        QMessageBox.information(self, "Exported", f"Logs exported to:\n{path}")

    def _clear_logs(self) -> None:
        if not confirm_destructive_action(
            self, "Clear Activity Logs", "Clear the in-memory activity log view?"
        ):
            return
        self._logger.clear()
        self.refresh()
