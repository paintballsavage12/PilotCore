"""Main RunePilot PySide6 application window with 11-item left navigation and global safety controls."""

from __future__ import annotations

import os
from pathlib import Path

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QIcon, QKeySequence, QPixmap, QShortcut
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from runepilot.assets import ensure_brand_assets
from runepilot.core.activity_logger import ActivityEntry, ActivityLogger
from runepilot.core.automation_engine import AutomationEngine
from runepilot.core.banking_manager import BankingManager
from runepilot.core.combat_manager import CombatManager
from runepilot.core.config_manager import ConfigManager
from runepilot.core.dependency_manager import DependencyManager
from runepilot.core.hotkey_manager import HotkeyManager
from runepilot.core.input_controller import InputController
from runepilot.core.inventory_manager import InventoryManager
from runepilot.core.models import (
    AppSettings,
    ServerProfile,
    SkillCategory,
    TelemetrySnapshot,
    TrainingConfig,
)
from runepilot.core.screen_recognition import ScreenRecognition
from runepilot.core.rustpilot_manager import RustPilotManager
from runepilot.core.server_profiles import ServerProfileManager
from runepilot.core.training_queue import TrainingQueueManager
from runepilot.core.update_manager import UpdateManager
from runepilot.core.window_manager import WindowManager
from runepilot.paths import AppPaths, cleanup_temp_files, resolve_app_paths
from runepilot.simulator import SimulatedRSCEnvironment
from runepilot.skills import SkillRegistry
from runepilot.ui.pages.activity_logs_page import ActivityLogsPage
from runepilot.ui.pages.calibration_wizard_page import CalibrationWizardPage
from runepilot.ui.pages.dashboard import DashboardPage
from runepilot.ui.pages.server_profiles_page import ServerProfilesPage
from runepilot.ui.pages.settings_page import SettingsPage
from runepilot.ui.pages.skill_category_page import SkillCategoryPage
from runepilot.ui.pages.training_queue_page import TrainingQueuePage
from runepilot.ui.pages.updates_page import UpdatesPage
from runepilot.ui.pilot_core_hub import PilotCoreHubPage
from runepilot.ui.quick_switcher import QuickSwitcherBar
from runepilot.ui.theme import PALETTE, STYLESHEET
from runepilot.ui.tutorial_dialog import TutorialDialog
from runepilot.ui.widgets import StatusBadge
from runepilot.version import APP_TITLE, __version__


class RunePilotMainWindow(QMainWindow):
    """Native black-and-purple desktop window integrating all RunePilot subsystems."""

    telemetry_signal = Signal(object)
    activity_signal = Signal(object)

    NAV_ITEMS = [
        ("dashboard", "Dashboard"),
        ("combat", "Combat"),
        ("gathering", "Gathering"),
        ("production", "Production"),
        ("other", "Other Skills"),
        ("queue", "Training Queue"),
        ("profiles", "Server Profiles"),
        ("calibration", "Calibration"),
        ("logs", "Activity Logs"),
        ("settings", "Settings"),
        ("updates", "Updates"),
    ]

    def __init__(self, paths: AppPaths | None = None, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.paths = paths or resolve_app_paths()
        cleanup_temp_files(self.paths, max_age_hours=24.0)
        self.brand_assets = ensure_brand_assets()

        self.setWindowTitle(f"{APP_TITLE} v{__version__}")
        self.resize(1340, 840)
        self.setMinimumSize(1080, 700)
        self.setStyleSheet(STYLESHEET)
        if self.brand_assets["png"].exists():
            self.setWindowIcon(QIcon(str(self.brand_assets["png"])))

        # Core services
        self.logger = ActivityLogger(self.paths.logs_dir)
        self.config_manager = ConfigManager(self.paths)
        self.settings: AppSettings = self.config_manager.load_settings()
        self.profile_manager = ServerProfileManager(self.paths)
        self.profiles = self.profile_manager.ensure_default_profiles()

        self.simulator = SimulatedRSCEnvironment()
        self.window_manager = WindowManager(self.simulator)
        self.recognition = ScreenRecognition(self.simulator)
        self.input_controller = InputController(
            self.logger, self.simulator, test_mode=self.settings.test_mode_default
        )
        self.inventory_manager = InventoryManager(self.recognition, self.input_controller)
        self.banking_manager = BankingManager(
            self.recognition, self.input_controller, self.logger
        )
        self.combat_manager = CombatManager(
            self.recognition, self.inventory_manager, self.input_controller, self.logger
        )
        self.skill_registry = SkillRegistry()
        self.queue_manager = TrainingQueueManager(self.config_manager)
        self.hotkey_manager = HotkeyManager(self.settings.hotkeys)
        self.dependency_manager = DependencyManager()
        self.rustpilot_manager = RustPilotManager(self.paths)
        self.engine = AutomationEngine(
            logger=self.logger,
            window_manager=self.window_manager,
            recognition=self.recognition,
            input_controller=self.input_controller,
            inventory=self.inventory_manager,
            banking=self.banking_manager,
            combat=self.combat_manager,
            skill_registry=self.skill_registry,
            queue_manager=self.queue_manager,
            simulator=self.simulator,
        )
        self.update_manager = UpdateManager(
            paths=self.paths,
            logger=self.logger,
            dependency_manager=self.dependency_manager,
            github_repo=self.settings.github_repo,
            channel=self.settings.update_channel,
            is_training_active_cb=self.engine.is_active,
        )

        self._active_profile: ServerProfile | None = None
        self._last_selected_config: TrainingConfig = (
            self.skill_registry.get("mining").default_config()  # type: ignore[union-attr]
        )
        self._shortcuts: list[QShortcut] = []

        # Restore active server profile
        if self.settings.active_server_profile_id:
            self._active_profile = self.profile_manager.get_profile(
                self.settings.active_server_profile_id
            )
        if self._active_profile is None and self.profiles:
            self._active_profile = self.profiles[0]
        self.engine.set_profile(self._active_profile)

        # Build UI shell
        self._build_layout()
        self._wire_signals()
        self._install_shortcuts()

        # Subscribe thread-safe Qt signals
        self.telemetry_signal.connect(self._on_telemetry)
        self.activity_signal.connect(self._on_activity)
        self.engine.subscribe_telemetry(lambda snap: self.telemetry_signal.emit(snap))
        self.logger.subscribe(lambda entry: self.activity_signal.emit(entry))

        # Periodic telemetry refresh timer
        self._timer = QTimer(self)
        self._timer.setInterval(1000)
        self._timer.timeout.connect(self._on_tick)
        self._timer.start()

        self._tutorial_prompted = False
        self._rustpilot_was_running = False
        self.logger.info("System", f"Pilot Core v{__version__} initialized (Test Mode: {self.input_controller.test_mode})")
        self._on_telemetry(self.engine.get_telemetry())

    def _on_tick(self) -> None:
        self._on_telemetry(self.engine.get_telemetry())
        rust_running = self.rustpilot_manager.is_running()
        if rust_running:
            self._rustpilot_was_running = True
            if not self.isVisible():
                # Keep Quick Switcher docked right over RustPilot while user is in RustPilot
                rect = self.rustpilot_manager.get_window_rect()
                if rect is not None:
                    self.quick_switcher.snap_to_window_rect(*rect)
                    if not self.quick_switcher.isVisible():
                        self.quick_switcher.show()
                    self.quick_switcher.raise_()
        elif self._rustpilot_was_running:
            self._rustpilot_was_running = False
            # If user was only in RustPilot (main window hidden), exit cleanly when RustPilot closes
            if not self.isVisible():
                self.close()
                return
        if self.root_stack.currentWidget() is self.hub_page:
            self.hub_page.refresh_status()

    def _build_layout(self) -> None:
        self.root_stack = QStackedWidget()
        self.setCentralWidget(self.root_stack)

        # View 0: Pilot Core Main Menu
        self.hub_page = PilotCoreHubPage(
            rustpilot_manager=self.rustpilot_manager,
            on_launch_runepilot=self.open_runepilot,
            on_open_settings=lambda: self.navigate_to("settings"),
            on_check_updates=self._open_updates_from_hub,
            on_open_tutorial=self.show_tutorial,
            on_rustpilot_launched=self._on_rustpilot_launched,
        )
        self.root_stack.addWidget(self.hub_page)

        # Compact always-on-top Quick Switcher bar for instant swapping while RustPilot is open
        self.quick_switcher = QuickSwitcherBar(
            on_open_hub=self._bring_hub_to_front,
            on_open_rustpilot=self.switch_to_rustpilot,
            on_open_runepilot=self._bring_runepilot_to_front,
            on_dismissed=self._on_switcher_dismissed,
        )

        # View 1: RunePilot Workspace
        workspace = QWidget()
        main_hbox = QHBoxLayout(workspace)
        main_hbox.setContentsMargins(0, 0, 0, 0)
        main_hbox.setSpacing(0)

        # Left navigation sidebar
        sidebar = QFrame()
        sidebar.setObjectName("Sidebar")
        sidebar.setFixedWidth(235)
        side_layout = QVBoxLayout(sidebar)
        side_layout.setContentsMargins(14, 16, 14, 14)
        side_layout.setSpacing(6)

        # Brand header
        brand_row = QHBoxLayout()
        logo_lbl = QLabel()
        logo_lbl.setStyleSheet("background: transparent;")
        if self.brand_assets["png"].exists():
            pix = QPixmap(str(self.brand_assets["png"])).scaled(
                36, 36, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation
            )
            logo_lbl.setPixmap(pix)
        brand_text = QVBoxLayout()
        brand_text.setSpacing(0)
        name_lbl = QLabel("RunePilot")
        name_lbl.setStyleSheet("font-size: 17px; font-weight: 800; color: #FFFFFF; background: transparent;")
        sub_lbl = QLabel(f"RSC Client v{__version__}")
        sub_lbl.setStyleSheet(f"font-size: 11px; color: {PALETTE['purple_secondary']}; background: transparent;")
        brand_text.addWidget(name_lbl)
        brand_text.addWidget(sub_lbl)
        brand_row.addWidget(logo_lbl)
        brand_row.addSpacing(8)
        brand_row.addLayout(brand_text)
        brand_row.addStretch()
        side_layout.addLayout(brand_row)
        side_layout.addSpacing(12)

        self.nav_buttons: dict[str, QPushButton] = {}
        for key, label in self.NAV_ITEMS:
            btn = QPushButton(label)
            btn.setObjectName("NavButton")
            btn.setProperty("active", False)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda _checked=False, k=key: self.navigate_to(k))
            self.nav_buttons[key] = btn
            side_layout.addWidget(btn)

        side_layout.addStretch()
        self.sidebar_profile_lbl = QLabel("")
        self.sidebar_profile_lbl.setWordWrap(True)
        self.sidebar_profile_lbl.setStyleSheet(
            f"font-size: 11px; color: {PALETTE['text_secondary']}; background: transparent; padding: 6px;"
        )
        side_layout.addWidget(self.sidebar_profile_lbl)
        main_hbox.addWidget(sidebar)

        # Right area: top bar + stacked pages
        right_vbox = QVBoxLayout()
        right_vbox.setContentsMargins(0, 0, 0, 0)
        right_vbox.setSpacing(0)

        topbar = QFrame()
        topbar.setObjectName("TopBar")
        topbar.setFixedHeight(52)
        tb = QHBoxLayout(topbar)
        tb.setContentsMargins(18, 0, 18, 0)
        self.back_to_hub_btn = QPushButton("← PilotCore")
        self.back_to_hub_btn.setToolTip("Return to the PilotCore main menu to switch between RustPilot and RunePilot")
        self.switch_rust_btn = QPushButton("Switch to RustPilot")
        self.switch_rust_btn.setToolTip("Launch or focus RustPilot without closing RunePilot")
        self.switch_rust_btn.setStyleSheet(
            "QPushButton { background-color: #C2410C; color: #FFFFFF; border: 1px solid #EA580C; "
            "border-radius: 6px; padding: 5px 12px; font-weight: 700; }"
            "QPushButton:hover { background-color: #EA580C; }"
        )
        self.top_tutorial_btn = QPushButton("Tutorial")
        self.top_tutorial_btn.setToolTip("Open the interactive RunePilot walkthrough")
        self.top_emerg_btn = QPushButton("EMERGENCY STOP (F9)")
        self.top_emerg_btn.setObjectName("DangerButton")
        tb.addWidget(self.back_to_hub_btn)
        tb.addSpacing(6)
        tb.addWidget(self.switch_rust_btn)
        tb.addStretch()
        tb.addWidget(self.top_tutorial_btn)
        tb.addSpacing(6)
        tb.addWidget(self.top_emerg_btn)
        right_vbox.addWidget(topbar)

        self.stack = QStackedWidget()
        self.dashboard_page = DashboardPage()
        self.combat_page = SkillCategoryPage(
            SkillCategory.COMBAT,
            self.skill_registry,
            self.config_manager,
            self.get_active_profile,
            self._start_skill_config,
            self._add_to_queue,
        )
        self.gathering_page = SkillCategoryPage(
            SkillCategory.GATHERING,
            self.skill_registry,
            self.config_manager,
            self.get_active_profile,
            self._start_skill_config,
            self._add_to_queue,
        )
        self.production_page = SkillCategoryPage(
            SkillCategory.PRODUCTION,
            self.skill_registry,
            self.config_manager,
            self.get_active_profile,
            self._start_skill_config,
            self._add_to_queue,
        )
        self.other_page = SkillCategoryPage(
            SkillCategory.OTHER,
            self.skill_registry,
            self.config_manager,
            self.get_active_profile,
            self._start_skill_config,
            self._add_to_queue,
        )
        self.queue_page = TrainingQueuePage(self.queue_manager, self._start_queue)
        self.profiles_page = ServerProfilesPage(
            self.profile_manager, self._on_profile_activated
        )
        self.calibration_page = CalibrationWizardPage(
            self.paths,
            self.window_manager,
            self.recognition,
            self.profile_manager,
            self.get_active_profile,
            self._on_profile_activated,
        )
        self.logs_page = ActivityLogsPage(self.logger)
        self.settings_page = SettingsPage(
            self.paths,
            self.settings,
            self.config_manager,
            self.hotkey_manager,
            self.dependency_manager,
            self._on_settings_saved,
            on_replay_tutorial=self.show_tutorial,
        )
        self.updates_page = UpdatesPage(
            self.settings,
            self.config_manager,
            self.update_manager,
            self.engine.is_active,
            self.close,
        )

        self.pages: dict[str, QWidget] = {
            "dashboard": self.dashboard_page,
            "combat": self.combat_page,
            "gathering": self.gathering_page,
            "production": self.production_page,
            "other": self.other_page,
            "queue": self.queue_page,
            "profiles": self.profiles_page,
            "calibration": self.calibration_page,
            "logs": self.logs_page,
            "settings": self.settings_page,
            "updates": self.updates_page,
        }
        for key, _label in self.NAV_ITEMS:
            self.stack.addWidget(self.pages[key])

        right_vbox.addWidget(self.stack, stretch=1)
        main_hbox.addLayout(right_vbox, stretch=1)

        self.runepilot_workspace = workspace
        self.root_stack.addWidget(self.runepilot_workspace)

        self._update_profile_indicators()
        # Start on the Pilot Core main menu (default RunePilot page stays ready on Dashboard)
        self.stack.setCurrentWidget(self.dashboard_page)
        self.show_hub()

    def _wire_signals(self) -> None:
        self.dashboard_page.start_btn.clicked.connect(self._start_default_or_last)
        self.dashboard_page.pause_btn.clicked.connect(self.engine.pause)
        self.dashboard_page.resume_btn.clicked.connect(self.engine.resume)
        self.dashboard_page.stop_btn.clicked.connect(lambda: self.engine.stop())
        self.dashboard_page.emergency_btn.clicked.connect(
            lambda: self.engine.emergency_stop()
        )
        self.back_to_hub_btn.clicked.connect(self.show_hub)
        self.switch_rust_btn.clicked.connect(self.switch_to_rustpilot)
        self.top_tutorial_btn.clicked.connect(self.show_tutorial)
        self.top_emerg_btn.clicked.connect(lambda: self.engine.emergency_stop())

        self.dashboard_page.test_mode_cb.toggled.connect(self._on_test_mode_toggled)
        self.dashboard_page.simulator_cb.toggled.connect(self._on_simulator_toggled)

        self.hotkey_manager.bind("start", self._start_default_or_last)
        self.hotkey_manager.bind("pause_resume", self.engine.toggle_pause_resume)
        self.hotkey_manager.bind("stop", self.engine.stop)
        self.hotkey_manager.bind("emergency_stop", self.engine.emergency_stop)

    def _install_shortcuts(self) -> None:
        for sc in self._shortcuts:
            sc.setParent(None)
        self._shortcuts.clear()

        hk = self.hotkey_manager.config
        bindings = [
            (hk.start, self._start_default_or_last),
            (hk.pause_resume, self.engine.toggle_pause_resume),
            (hk.stop, self.engine.stop),
            (hk.emergency_stop, self.engine.emergency_stop),
        ]
        for seq, cb in bindings:
            sc = QShortcut(QKeySequence(seq), self)
            sc.activated.connect(cb)
            self._shortcuts.append(sc)

        self.dashboard_page.start_btn.setText(f"Start Training ({hk.start})")
        self.dashboard_page.pause_btn.setText(f"Pause ({hk.pause_resume})")
        self.dashboard_page.resume_btn.setText(f"Resume ({hk.pause_resume})")
        self.dashboard_page.stop_btn.setText(f"Stop ({hk.stop})")
        self.dashboard_page.emergency_btn.setText(f"EMERGENCY STOP ({hk.emergency_stop})")
        self.top_emerg_btn.setText(f"EMERGENCY STOP ({hk.emergency_stop})")

    def _on_rustpilot_launched(self) -> None:
        """Close/hide the PilotCore main menu while the user is in RustPilot, keeping Quick Switcher visible."""
        self._rustpilot_was_running = self.rustpilot_manager.is_running()
        self.quick_switcher.reset_position_tracking()
        self.hide()
        self.show_quick_switcher()

    def _on_switcher_dismissed(self) -> None:
        """If the user dismisses the floating switcher while PilotCore is hidden, exit cleanly."""
        if not self.isVisible():
            self.close()

    def show_quick_switcher(self) -> None:
        """Show the floating always-on-top Quick Switcher bar so users can swap apps without closing."""
        rect = self.rustpilot_manager.get_window_rect()
        if rect is not None:
            self.quick_switcher.snap_to_window_rect(*rect)
        elif not self.quick_switcher.isVisible():
            self.quick_switcher.position_top_center()
        self.quick_switcher.show()
        self.quick_switcher.raise_()

    def switch_to_rustpilot(self) -> None:
        """Launch or focus RustPilot without closing RunePilot."""
        self.hub_page.launch_or_focus_rustpilot()

    def _bring_hub_to_front(self) -> None:
        self.rustpilot_manager.hide_window()
        self.quick_switcher.hide()
        self.show_hub()
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def _bring_runepilot_to_front(self) -> None:
        self.rustpilot_manager.hide_window()
        self.quick_switcher.hide()
        self.open_runepilot()
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def show_hub(self) -> None:
        """Switch to the Pilot Core main menu screen."""
        self.rustpilot_manager.hide_window()
        self.hub_page.refresh_status()
        self.root_stack.setCurrentWidget(self.hub_page)

    def open_runepilot(self) -> None:
        """Enter the RunePilot workspace from the Pilot Core hub."""
        self.rustpilot_manager.hide_window()
        self.navigate_to("dashboard")
        if (
            not self._tutorial_prompted
            and not self.settings.tutorial_completed
            and os.environ.get("QT_QPA_PLATFORM", "").lower() != "offscreen"
        ):
            self._tutorial_prompted = True
            QTimer.singleShot(250, self.show_tutorial)

    def _open_updates_from_hub(self) -> None:
        self.navigate_to("updates")
        if hasattr(self.updates_page, "_check_updates"):
            QTimer.singleShot(150, self.updates_page._check_updates)  # type: ignore[attr-defined]

    def navigate_to(self, page_key: str) -> None:
        if page_key not in self.pages:
            return
        self.root_stack.setCurrentWidget(self.runepilot_workspace)
        self.stack.setCurrentWidget(self.pages[page_key])
        for key, btn in self.nav_buttons.items():
            btn.setProperty("active", key == page_key)
            btn.style().unpolish(btn)
            btn.style().polish(btn)
        page = self.pages[page_key]
        if hasattr(page, "refresh"):
            page.refresh()  # type: ignore[operator]

    def get_active_profile(self) -> ServerProfile | None:
        return self._active_profile

    def _on_profile_activated(self, profile: ServerProfile) -> None:
        self._active_profile = profile
        self.settings.active_server_profile_id = profile.profile_id
        self.config_manager.save_settings(self.settings)
        self.engine.set_profile(profile)
        self._update_profile_indicators()
        self.logger.info("Profile", f"Active server profile set to '{profile.name}'.")

    def _update_profile_indicators(self) -> None:
        if self._active_profile:
            p = self._active_profile
            status = p.calibration_status().value
            self.sidebar_profile_lbl.setText(f"Active Server:\n{p.name}\n({status})")
        else:
            self.sidebar_profile_lbl.setText("Active Server:\nNone Selected")

    def _on_test_mode_toggled(self, enabled: bool) -> None:
        self.engine.set_test_mode(enabled)
        self._update_profile_indicators()

    def _on_simulator_toggled(self, enabled: bool) -> None:
        self.window_manager.set_simulator(self.simulator, enabled)
        self.recognition.set_simulator(self.simulator, enabled)
        self.input_controller.set_simulator(self.simulator, enabled)
        if enabled:
            sim_prof = self.simulator.build_calibrated_profile(
                self.paths.calibration_images_dir
            )
            self.profile_manager.save_profile(sim_prof)
            self.profiles_page.refresh(select_id=sim_prof.profile_id)
            self._on_profile_activated(sim_prof)
            self.logger.success(
                "Simulator",
                "Enabled built-in Simulated RSC Environment with calibrated test templates.",
            )
        else:
            self.logger.info("Simulator", "Switched back to live OS window mode.")
        self._update_profile_indicators()
        self._on_telemetry(self.engine.get_telemetry())

    def _start_skill_config(self, config: TrainingConfig) -> None:
        self._last_selected_config = config
        ok, msg = self.engine.start_training(config, self._active_profile)
        if not ok:
            QMessageBox.warning(self, "Cannot Start Training", msg)
            return
        self.navigate_to("dashboard")

    def _start_default_or_last(self) -> None:
        if self.queue_manager.items:
            self._start_queue()
            return
        self._start_skill_config(self._last_selected_config)

    def _add_to_queue(self, config: TrainingConfig) -> None:
        self.queue_manager.add_task(config)
        self.queue_page.refresh()

    def _start_queue(self) -> None:
        ok, msg = self.engine.start_queue(self._active_profile)
        if not ok:
            QMessageBox.warning(self, "Training Queue", msg)
            return
        self.navigate_to("dashboard")

    def show_tutorial(self) -> None:
        """Open the interactive getting-started tutorial dialog."""
        dlg = TutorialDialog(
            navigate_cb=self.navigate_to,
            dont_show_default=True,
            parent=self,
        )
        dlg.exec()
        if dlg.skipped or dlg.completed or dlg.should_suppress_startup:
            self.settings.tutorial_completed = dlg.should_suppress_startup or dlg.skipped
            self.config_manager.save_settings(self.settings)

    def _on_settings_saved(self, settings: AppSettings) -> None:
        self.settings = settings
        self._install_shortcuts()

    def _on_telemetry(self, snap: TelemetrySnapshot) -> None:
        self.dashboard_page.update_telemetry(snap)

    def _on_activity(self, entry: ActivityEntry) -> None:
        self.dashboard_page.append_activity(entry)
        self.logs_page.append_entry(entry)

    def closeEvent(self, event) -> None:  # type: ignore[override]
        self._timer.stop()
        if hasattr(self, "quick_switcher"):
            self.quick_switcher.close()
        if self.isVisible() and self.rustpilot_manager.is_running():
            # Prevent a hidden RustPilot.exe from lingering in the background if user closes Pilot Core
            self.rustpilot_manager.stop()
        if self.engine.is_active():
            self.engine.stop("Application closing")
        self.logger.close()
        super().closeEvent(event)
