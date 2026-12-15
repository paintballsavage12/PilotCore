"""Settings page: customizable hotkeys, safety defaults, storage management, and dependency health."""

from __future__ import annotations

from typing import Callable

from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QFormLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from runepilot.core.config_manager import ConfigManager
from runepilot.core.dependency_manager import DependencyManager
from runepilot.core.hotkey_manager import VALID_HOTKEYS, HotkeyManager
from runepilot.core.models import AppSettings, HotkeyConfig
from runepilot.paths import AppPaths, cleanup_temp_files
from runepilot.ui.widgets import Card, make_page_header


class SettingsPage(QWidget):
    """Customizable hotkeys, safety settings, AppData paths, and bundled dependency verification."""

    def __init__(
        self,
        paths: AppPaths,
        settings: AppSettings,
        config_manager: ConfigManager,
        hotkey_manager: HotkeyManager,
        dependency_manager: DependencyManager,
        on_settings_saved: Callable[[AppSettings], None],
        on_replay_tutorial: Callable[[], None] | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._paths = paths
        self._settings = settings
        self._config_manager = config_manager
        self._hotkey_manager = hotkey_manager
        self._deps = dependency_manager
        self._on_saved = on_settings_saved
        self._on_replay_tutorial = on_replay_tutorial

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        host = QWidget()
        layout = QVBoxLayout(host)
        layout.setContentsMargins(20, 18, 20, 20)
        layout.setSpacing(14)

        layout.addWidget(
            make_page_header(
                "Settings",
                "Customize hotkeys, safety defaults, user data maintenance, and verify bundled runtime dependencies.",
            )
        )

        # Hotkeys card
        hk_card = Card()
        hk_layout = QVBoxLayout(hk_card)
        hk_layout.setContentsMargins(16, 14, 16, 14)
        hk_title = QLabel("CUSTOMIZABLE HOTKEYS")
        hk_title.setObjectName("CardTitle")
        hk_layout.addWidget(hk_title)

        hk_form = QFormLayout()
        self.hk_start = QComboBox()
        self.hk_pause = QComboBox()
        self.hk_stop = QComboBox()
        self.hk_emerg = QComboBox()
        for combo, val in (
            (self.hk_start, settings.hotkeys.start),
            (self.hk_pause, settings.hotkeys.pause_resume),
            (self.hk_stop, settings.hotkeys.stop),
            (self.hk_emerg, settings.hotkeys.emergency_stop),
        ):
            combo.addItems(VALID_HOTKEYS)
            combo.setCurrentText(val)

        hk_form.addRow("Start Training:", self.hk_start)
        hk_form.addRow("Pause / Resume:", self.hk_pause)
        hk_form.addRow("Stop Training:", self.hk_stop)
        hk_form.addRow("Emergency Stop:", self.hk_emerg)
        hk_layout.addLayout(hk_form)
        layout.addWidget(hk_card)

        # Safety & Storage card
        safe_card = Card()
        safe_layout = QVBoxLayout(safe_card)
        safe_layout.setContentsMargins(16, 14, 16, 14)
        stitle = QLabel("SAFETY & DATA STORAGE")
        stitle.setObjectName("CardTitle")
        safe_layout.addWidget(stitle)

        self.test_mode_default_cb = QCheckBox("Start PilotCore in Recognition-Only Test Mode by default")
        self.test_mode_default_cb.setChecked(settings.test_mode_default)
        self.confirm_dest_cb = QCheckBox("Require explicit confirmation before destructive actions")
        self.confirm_dest_cb.setChecked(settings.confirm_destructive_actions)
        self.min_conf_spin = QDoubleSpinBox()
        self.min_conf_spin.setRange(0.50, 0.99)
        self.min_conf_spin.setSingleStep(0.02)
        self.min_conf_spin.setValue(settings.min_recognition_confidence)

        sf = QFormLayout()
        sf.addRow("", self.test_mode_default_cb)
        sf.addRow("", self.confirm_dest_cb)
        sf.addRow("Default Min Recognition Confidence:", self.min_conf_spin)
        sf.addRow("User Settings & Profiles Dir:", QLabel(str(paths.roaming_dir)))
        sf.addRow("Logs, Backups & Temp Dir:", QLabel(str(paths.local_dir)))
        safe_layout.addLayout(sf)

        btn_row = QHBoxLayout()
        self.save_btn = QPushButton("Save Settings")
        self.save_btn.setObjectName("PrimaryButton")
        self.clean_temp_btn = QPushButton("Clean Temporary Files Now")
        self.replay_tutorial_btn = QPushButton("Replay Interactive Tutorial")
        btn_row.addWidget(self.save_btn)
        btn_row.addWidget(self.clean_temp_btn)
        btn_row.addWidget(self.replay_tutorial_btn)
        btn_row.addStretch()
        safe_layout.addLayout(btn_row)
        layout.addWidget(safe_card)

        # Bundled Dependencies Health card
        dep_card = Card()
        dep_layout = QVBoxLayout(dep_card)
        dep_layout.setContentsMargins(16, 14, 16, 14)
        dtitle = QLabel("BUNDLED RUNTIME & DEPENDENCY STATUS")
        dtitle.setObjectName("CardTitle")
        dep_layout.addWidget(dtitle)

        self.dep_table = QTableWidget(0, 4)
        self.dep_table.setHorizontalHeaderLabels(["Component", "Version", "Source", "Status"])
        self.dep_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.dep_table.setMinimumHeight(200)
        dep_layout.addWidget(self.dep_table)
        layout.addWidget(dep_card)

        layout.addStretch()
        scroll.setWidget(host)
        outer.addWidget(scroll)

        self.save_btn.clicked.connect(self._save)
        self.clean_temp_btn.clicked.connect(self._clean_temp)
        if self._on_replay_tutorial is not None:
            self.replay_tutorial_btn.clicked.connect(self._on_replay_tutorial)
        else:
            self.replay_tutorial_btn.setVisible(False)
        self._populate_dependencies()

    def _populate_dependencies(self) -> None:
        statuses = self._deps.check_all()
        self.dep_table.setRowCount(len(statuses))
        for idx, s in enumerate(statuses):
            self.dep_table.setItem(idx, 0, QTableWidgetItem(s.name))
            self.dep_table.setItem(idx, 1, QTableWidgetItem(s.version))
            self.dep_table.setItem(idx, 2, QTableWidgetItem(s.source))
            self.dep_table.setItem(idx, 3, QTableWidgetItem("OK" if s.installed else "Missing"))

    def _save(self) -> None:
        hk = HotkeyConfig(
            start=self.hk_start.currentText(),
            pause_resume=self.hk_pause.currentText(),
            stop=self.hk_stop.currentText(),
            emergency_stop=self.hk_emerg.currentText(),
        )
        errors = self._hotkey_manager.update_config(hk)
        if errors:
            QMessageBox.warning(self, "Hotkey Conflict", "\n".join(errors))
            return
        self._settings.hotkeys = hk
        self._settings.test_mode_default = self.test_mode_default_cb.isChecked()
        self._settings.confirm_destructive_actions = self.confirm_dest_cb.isChecked()
        self._settings.min_recognition_confidence = float(self.min_conf_spin.value())
        self._config_manager.save_settings(self._settings)
        self._on_saved(self._settings)
        QMessageBox.information(self, "Settings Saved", "Your PilotCore settings and hotkeys have been saved.")

    def _clean_temp(self) -> None:
        removed = cleanup_temp_files(self._paths, max_age_hours=0)
        QMessageBox.information(
            self, "Cleanup Complete", f"Removed {removed} temporary file(s) from {self._paths.temp_dir}."
        )
