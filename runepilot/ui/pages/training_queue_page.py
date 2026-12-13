"""Training Queue page: multi-skill sequential training with reorder, pause/resume, and manual-prep alerts."""

from __future__ import annotations

from typing import Callable

from PySide6.QtWidgets import (
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from runepilot.core.training_queue import TrainingQueueManager
from runepilot.ui.widgets import Card, confirm_destructive_action, make_page_header


class TrainingQueuePage(QWidget):
    """Manage ordered multi-skill training jobs."""

    def __init__(
        self,
        queue_manager: TrainingQueueManager,
        on_start_queue: Callable[[], None],
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._queue = queue_manager
        self._on_start_queue = on_start_queue

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(12)

        layout.addWidget(
            make_page_header(
                "Training Queue",
                "Chain multiple skills and target levels sequentially. RunePilot validates each next routine and pauses when manual preparation is required.",
            )
        )

        # Toolbar card
        bar_card = Card()
        bar = QHBoxLayout(bar_card)
        bar.setContentsMargins(14, 10, 14, 10)

        self.run_queue_btn = QPushButton("Start Queue")
        self.run_queue_btn.setObjectName("SuccessButton")
        self.move_up_btn = QPushButton("Move Up")
        self.move_down_btn = QPushButton("Move Down")
        self.pause_btn = QPushButton("Pause / Resume Task")
        self.pause_btn.setObjectName("WarningButton")
        self.remove_btn = QPushButton("Remove Task")
        self.clear_btn = QPushButton("Clear Queue")
        self.clear_btn.setObjectName("DangerButton")

        for b in (
            self.run_queue_btn,
            self.move_up_btn,
            self.move_down_btn,
            self.pause_btn,
            self.remove_btn,
            self.clear_btn,
        ):
            bar.addWidget(b)
        bar.addStretch()
        layout.addWidget(bar_card)

        # Table card
        tbl_card = Card()
        tbl_layout = QVBoxLayout(tbl_card)
        tbl_layout.setContentsMargins(14, 14, 14, 14)

        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels(
            ["#", "Skill", "Levels", "Method / Resource", "Manual Prep", "Status"]
        )
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        tbl_layout.addWidget(self.table)

        hint = QLabel(
            "Tip: Add configured skills from Combat, Gathering, Production, or Other Skills using 'Add to Training Queue'."
        )
        hint.setObjectName("PageSubtitle")
        tbl_layout.addWidget(hint)
        layout.addWidget(tbl_card, stretch=1)

        self.run_queue_btn.clicked.connect(self._on_start_queue)
        self.move_up_btn.clicked.connect(lambda: self._move(-1))
        self.move_down_btn.clicked.connect(lambda: self._move(1))
        self.pause_btn.clicked.connect(self._toggle_pause)
        self.remove_btn.clicked.connect(self._remove_selected)
        self.clear_btn.clicked.connect(self._clear_all)

        self.refresh()

    def _selected_item_id(self) -> str | None:
        row = self.table.currentRow()
        items = self._queue.items
        if 0 <= row < len(items):
            return items[row].item_id
        return None

    def _move(self, direction: int) -> None:
        item_id = self._selected_item_id()
        if item_id and self._queue.move_task(item_id, direction):
            self.refresh()

    def _toggle_pause(self) -> None:
        item_id = self._selected_item_id()
        if item_id:
            self._queue.toggle_pause(item_id)
            self.refresh()

    def _remove_selected(self) -> None:
        item_id = self._selected_item_id()
        if not item_id:
            return
        if not confirm_destructive_action(
            self, "Remove Queued Task", "Remove the selected task from the Training Queue?"
        ):
            return
        self._queue.remove_task(item_id)
        self.refresh()

    def _clear_all(self) -> None:
        if not self._queue.items:
            return
        if not confirm_destructive_action(
            self,
            "Clear Training Queue",
            "Remove ALL tasks from the Training Queue? This cannot be undone.",
        ):
            return
        self._queue.clear_all()
        self.refresh()

    def refresh(self) -> None:
        items = self._queue.items
        self.table.setRowCount(len(items))
        for idx, it in enumerate(items):
            cfg = it.config
            self.table.setItem(idx, 0, QTableWidgetItem(str(idx + 1)))
            self.table.setItem(idx, 1, QTableWidgetItem(cfg.skill_id.title()))
            self.table.setItem(
                idx, 2, QTableWidgetItem(f"Lvl {cfg.current_level} -> {cfg.target_level}")
            )
            self.table.setItem(
                idx, 3, QTableWidgetItem(f"{cfg.training_method or 'Default'} ({cfg.resource_type or 'Configured'})")
            )
            prep = "Pause Required" if cfg.requires_manual_prep else "Auto-Advance"
            self.table.setItem(idx, 4, QTableWidgetItem(prep))
            self.table.setItem(idx, 5, QTableWidgetItem(it.status))
