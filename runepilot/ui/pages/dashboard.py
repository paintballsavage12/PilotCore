"""Dashboard page: live telemetry, training controls, safety toggles, and recent activity."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from runepilot.core.activity_logger import ActivityEntry
from runepilot.core.models import EngineState, TelemetrySnapshot
from runepilot.ui.theme import PALETTE
from runepilot.ui.widgets import Card, StatCard, StatusBadge, make_page_header
from runepilot.version import __version__


class DashboardPage(QWidget):
    """Main operational overview with honest telemetry and prominent safety controls."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        content = QWidget()
        layout = QVBoxLayout(content)
        layout.setContentsMargins(20, 18, 20, 20)
        layout.setSpacing(14)

        # Header row
        header_row = QHBoxLayout()
        header_row.addWidget(
            make_page_header(
                "Dashboard",
                "Live training status, verified telemetry, and immediate safety controls.",
            )
        )
        header_row.addStretch()
        self.version_badge = StatusBadge(f"v{__version__}", "purple")
        header_row.addWidget(self.version_badge)
        layout.addLayout(header_row)

        # Control bar card
        ctrl_card = Card()
        ctrl_layout = QVBoxLayout(ctrl_card)
        ctrl_layout.setContentsMargins(16, 14, 16, 14)
        ctrl_layout.setSpacing(10)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(10)

        self.start_btn = QPushButton("Start Training (F6)")
        self.start_btn.setObjectName("SuccessButton")
        self.pause_btn = QPushButton("Pause (F7)")
        self.pause_btn.setObjectName("WarningButton")
        self.resume_btn = QPushButton("Resume (F7)")
        self.resume_btn.setObjectName("PrimaryButton")
        self.stop_btn = QPushButton("Stop (F8)")
        self.emergency_btn = QPushButton("EMERGENCY STOP (F9)")
        self.emergency_btn.setObjectName("DangerButton")

        for b in (
            self.start_btn,
            self.pause_btn,
            self.resume_btn,
            self.stop_btn,
            self.emergency_btn,
        ):
            b.setMinimumHeight(38)
            btn_row.addWidget(b)
        ctrl_layout.addLayout(btn_row)

        # Safety & testing toggles
        toggle_row = QHBoxLayout()
        self.test_mode_cb = QCheckBox(
            "Recognition-Only Test Mode (safe preview — no mouse/keyboard input sent)"
        )
        self.test_mode_cb.setChecked(True)
        self.simulator_cb = QCheckBox(
            "Use Built-In Simulated RSC Environment (offline testing)"
        )
        toggle_row.addWidget(self.test_mode_cb)
        toggle_row.addSpacing(18)
        toggle_row.addWidget(self.simulator_cb)
        toggle_row.addStretch()
        ctrl_layout.addLayout(toggle_row)
        layout.addWidget(ctrl_card)

        # Telemetry grid (4 columns x 3 rows = 12 honest telemetry cards)
        grid = QGridLayout()
        grid.setSpacing(12)

        self.card_connection = StatCard("Game Connection", "Not Connected")
        self.card_status = StatCard("Training Status", "Idle")
        self.card_skill = StatCard("Selected Skill", "None Selected")
        self.card_levels = StatCard("Current / Target Level", "Unavailable")

        self.card_xp = StatCard("XP Gained", "Unavailable")
        self.card_xphr = StatCard("XP / Hour", "Unavailable")
        self.card_runtime = StatCard("Runtime", "00:00:00")
        self.card_inventory = StatCard("Inventory Status", "Unavailable")

        self.card_supplies = StatCard("Supplies Remaining", "Unavailable")
        self.card_health = StatCard("Health Status", "Unavailable")
        self.card_completed = StatCard("Completed Tasks", "0")
        self.card_action = StatCard("Current Action", "Idle")

        cards = [
            self.card_connection,
            self.card_status,
            self.card_skill,
            self.card_levels,
            self.card_xp,
            self.card_xphr,
            self.card_runtime,
            self.card_inventory,
            self.card_supplies,
            self.card_health,
            self.card_completed,
            self.card_action,
        ]
        for idx, card in enumerate(cards):
            grid.addWidget(card, idx // 4, idx % 4)
        layout.addLayout(grid)

        # Recent activity card
        activity_card = Card()
        act_layout = QVBoxLayout(activity_card)
        act_layout.setContentsMargins(16, 14, 16, 14)
        act_layout.setSpacing(8)
        act_title = QLabel("RECENT ACTIVITY")
        act_title.setObjectName("CardTitle")
        act_layout.addWidget(act_title)

        self.activity_list = QListWidget()
        self.activity_list.setMinimumHeight(180)
        act_layout.addWidget(self.activity_list)
        layout.addWidget(activity_card)

        layout.addStretch()
        scroll.setWidget(content)
        outer.addWidget(scroll)

    def update_telemetry(self, snap: TelemetrySnapshot) -> None:
        self.card_connection.set_value(
            "Connected" if snap.game_connected else "Not Connected",
            snap.game_window_title,
            color=PALETTE["success"] if snap.game_connected else PALETTE["warning"],
        )

        state_color = {
            EngineState.RUNNING: PALETTE["success"],
            EngineState.PAUSED: PALETTE["warning"],
            EngineState.PAUSED_WINDOW_LOST: PALETTE["warning"],
            EngineState.PAUSED_MANUAL_PREP: PALETTE["warning"],
            EngineState.EMERGENCY_STOPPED: PALETTE["error"],
            EngineState.ERROR: PALETTE["error"],
        }.get(snap.engine_state, PALETTE["text_primary"])
        mode_sub = "Test Mode (Preview Only)" if snap.test_mode else (
            "Simulated RSC Client" if snap.simulated_mode else "Live Input Mode"
        )
        self.card_status.set_value(snap.engine_state.value, mode_sub, color=state_color)

        self.card_skill.set_value(
            snap.selected_skill or "None Selected",
            "Active training module" if snap.selected_skill else "Configure a skill or queue",
            unavailable=snap.selected_skill is None,
        )

        if snap.current_level is not None and snap.target_level is not None:
            self.card_levels.set_value(
                f"Lvl {snap.current_level} -> {snap.target_level}",
                "Simulated live tracking" if snap.simulated_mode else "Configured bounds",
            )
        else:
            self.card_levels.set_value(
                "Unavailable",
                "Requires skill configuration or calibration",
                unavailable=True,
            )

        if snap.xp_gained is not None:
            self.card_xp.set_value(f"{snap.xp_gained:,} XP", "Measured in session")
        else:
            self.card_xp.set_value(
                "Unavailable",
                "Requires calibrated XP/skill detection",
                unavailable=True,
            )

        if snap.xp_per_hour is not None:
            self.card_xphr.set_value(f"{snap.xp_per_hour:,.0f} / hr", "Measured rate")
        else:
            self.card_xphr.set_value(
                "Unavailable",
                "Requires reliable XP detection",
                unavailable=True,
            )

        hrs = int(snap.runtime_seconds // 3600)
        mins = int((snap.runtime_seconds % 3600) // 60)
        secs = int(snap.runtime_seconds % 60)
        self.card_runtime.set_value(f"{hrs:02d}:{mins:02d}:{secs:02d}", "Session elapsed")

        if snap.inventory_used is not None:
            self.card_inventory.set_value(
                f"{snap.inventory_used} / {snap.inventory_capacity}",
                "Classic 30-slot grid",
            )
        else:
            self.card_inventory.set_value(
                "Unavailable",
                "Calibrate inventory boundaries",
                unavailable=True,
            )

        if snap.supplies_remaining is not None:
            self.card_supplies.set_value(str(snap.supplies_remaining), "Detected items")
        else:
            self.card_supplies.set_value(
                "Unavailable",
                "Calibrate item template",
                unavailable=True,
            )

        if snap.health_percent is not None:
            hp_color = (
                PALETTE["success"]
                if snap.health_percent >= 60
                else (PALETTE["warning"] if snap.health_percent >= 35 else PALETTE["error"])
            )
            self.card_health.set_value(
                f"{snap.health_percent:.0f}%", "Detected from health bar", color=hp_color
            )
        else:
            self.card_health.set_value(
                "Unavailable",
                "Calibrate health indicator",
                unavailable=True,
            )

        self.card_completed.set_value(str(snap.completed_tasks), "Finished routines")
        conf_txt = (
            f"Last confidence: {snap.last_confidence:.0%}"
            if snap.last_confidence is not None
            else (snap.last_error or "Ready")
        )
        self.card_action.set_value(snap.current_action, conf_txt)

        is_running = snap.engine_state == EngineState.RUNNING
        is_paused = snap.engine_state in (
            EngineState.PAUSED,
            EngineState.PAUSED_WINDOW_LOST,
            EngineState.PAUSED_MANUAL_PREP,
        )
        self.start_btn.setEnabled(not is_running and not is_paused)
        self.pause_btn.setEnabled(is_running)
        self.resume_btn.setEnabled(is_paused)
        self.stop_btn.setEnabled(is_running or is_paused)

    def append_activity(self, entry: ActivityEntry) -> None:
        item = QListWidgetItem(
            f"[{entry.timestamp}] [{entry.level}] [{entry.category}] {entry.message}"
        )
        color = {
            "SUCCESS": PALETTE["success"],
            "WARNING": PALETTE["warning"],
            "ERROR": PALETTE["error"],
        }.get(entry.level, PALETTE["text_primary"])
        item.setForeground(Qt.GlobalColor.white)
        from PySide6.QtGui import QColor

        item.setForeground(QColor(color))
        self.activity_list.addItem(item)
        while self.activity_list.count() > 80:
            self.activity_list.takeItem(0)
        self.activity_list.scrollToBottom()
