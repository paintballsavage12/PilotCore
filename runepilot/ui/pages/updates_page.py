"""Updates page: mandatory in-app GitHub Releases updater with incremental diffing & settings."""

from __future__ import annotations

from typing import Callable

from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from runepilot.core.config_manager import ConfigManager
from runepilot.core.models import AppSettings
from runepilot.core.update_manager import ReleaseInfo, UpdateManager
from runepilot.ui.widgets import Card, StatusBadge, confirm_destructive_action, make_page_header


class UpdatesPage(QWidget):
    """In-app one-download updater accessible from the main navigation menu."""

    def __init__(
        self,
        settings: AppSettings,
        config_manager: ConfigManager,
        update_manager: UpdateManager,
        is_training_active: Callable[[], bool],
        on_request_close_for_update: Callable[[], None],
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._settings = settings
        self._config_manager = config_manager
        self._updater = update_manager
        self._is_training_active = is_training_active
        self._on_request_close = on_request_close_for_update
        self._latest_release: ReleaseInfo | None = None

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
                "Updates",
                "In-app GitHub Releases updater. Downloads only changed files whenever possible, verifies SHA-256 integrity, preserves all user data, and rolls back automatically on failure.",
            )
        )

        # Version status card
        ver_card = Card()
        v_layout = QVBoxLayout(ver_card)
        v_layout.setContentsMargins(16, 14, 16, 14)
        v_layout.setSpacing(10)

        top = QHBoxLayout()
        self.installed_label = QLabel(f"Installed Version: v{update_manager.current_version}")
        self.installed_label.setStyleSheet("font-size: 16px; font-weight: 700; background: transparent;")
        self.latest_label = QLabel("Latest Available: Not Checked Yet")
        self.latest_label.setObjectName("PageSubtitle")
        self.update_badge = StatusBadge("Not Checked", "neutral")
        top.addWidget(self.installed_label)
        top.addSpacing(16)
        top.addWidget(self.latest_label)
        top.addStretch()
        top.addWidget(self.update_badge)
        v_layout.addLayout(top)

        btn_row = QHBoxLayout()
        self.check_btn = QPushButton("Check for Updates")
        self.check_btn.setObjectName("PrimaryButton")
        self.install_btn = QPushButton("Download & Install Update")
        self.install_btn.setObjectName("SuccessButton")
        self.install_btn.setEnabled(False)
        btn_row.addWidget(self.check_btn)
        btn_row.addWidget(self.install_btn)
        btn_row.addStretch()
        v_layout.addLayout(btn_row)

        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        v_layout.addWidget(self.progress_bar)

        self.status_label = QLabel(
            "User settings, server profiles, calibration images, training profiles, and hotkeys are preserved across every update."
        )
        self.status_label.setObjectName("PageSubtitle")
        self.status_label.setWordWrap(True)
        v_layout.addWidget(self.status_label)
        layout.addWidget(ver_card)

        # Release notes card
        notes_card = Card()
        n_layout = QVBoxLayout(notes_card)
        n_layout.setContentsMargins(16, 14, 16, 14)
        nt = QLabel("RELEASE NOTES & CHANGES")
        nt.setObjectName("CardTitle")
        n_layout.addWidget(nt)
        self.notes_view = QTextEdit()
        self.notes_view.setReadOnly(True)
        self.notes_view.setMinimumHeight(140)
        self.notes_view.setPlainText("Click 'Check for Updates' to retrieve the latest release notes from GitHub Releases.")
        n_layout.addWidget(self.notes_view)
        layout.addWidget(notes_card)

        # Update settings & repository card
        cfg_card = Card()
        c_layout = QVBoxLayout(cfg_card)
        c_layout.setContentsMargins(16, 14, 16, 14)
        ct = QLabel("UPDATE SETTINGS & GITHUB REPOSITORY")
        ct.setObjectName("CardTitle")
        c_layout.addWidget(ct)

        form = QFormLayout()
        self.repo_edit = QLineEdit(settings.github_repo)
        self.repo_edit.setPlaceholderText("owner/repo (e.g. runepilot/runepilot)")
        self.channel_combo = QComboBox()
        self.channel_combo.addItems(["stable", "beta"])
        self.channel_combo.setCurrentText(settings.update_channel)

        self.auto_check_cb = QCheckBox("Automatically check for updates on launch")
        self.auto_check_cb.setChecked(settings.auto_check_updates)
        self.auto_download_cb = QCheckBox("Automatically download available updates in background")
        self.auto_download_cb.setChecked(settings.auto_download_updates)
        self.auto_install_cb = QCheckBox("Automatically install updates when idle (never interrupts active training)")
        self.auto_install_cb.setChecked(settings.auto_install_when_idle)
        self.notify_cb = QCheckBox("Notify in application menu when an update is available")
        self.notify_cb.setChecked(settings.notify_update_available)

        form.addRow("GitHub Repository:", self.repo_edit)
        form.addRow("Release Channel:", self.channel_combo)
        form.addRow("", self.auto_check_cb)
        form.addRow("", self.auto_download_cb)
        form.addRow("", self.auto_install_cb)
        form.addRow("", self.notify_cb)
        c_layout.addLayout(form)

        self.save_cfg_btn = QPushButton("Save Update Settings")
        self.save_cfg_btn.setObjectName("PrimaryButton")
        c_layout.addWidget(self.save_cfg_btn)
        layout.addWidget(cfg_card)

        layout.addStretch()
        scroll.setWidget(host)
        outer.addWidget(scroll)

        self.check_btn.clicked.connect(self._check_updates)
        self.install_btn.clicked.connect(self._download_and_install)
        self.save_cfg_btn.clicked.connect(self._save_settings)

    def _save_settings(self) -> None:
        repo = self.repo_edit.text().strip()
        channel = self.channel_combo.currentText()
        self._settings.github_repo = repo
        self._settings.update_channel = channel
        self._settings.auto_check_updates = self.auto_check_cb.isChecked()
        self._settings.auto_download_updates = self.auto_download_cb.isChecked()
        self._settings.auto_install_when_idle = self.auto_install_cb.isChecked()
        self._settings.notify_update_available = self.notify_cb.isChecked()
        self._updater.set_github_repo(repo)
        self._updater.set_channel(channel)
        self._config_manager.save_settings(self._settings)
        QMessageBox.information(self, "Saved", "Update settings saved.")

    def _check_updates(self) -> None:
        self._updater.set_github_repo(self.repo_edit.text().strip())
        self._updater.set_channel(self.channel_combo.currentText())
        self.status_label.setText("Checking GitHub Releases...")
        try:
            rel = self._updater.check_for_updates()
        except Exception as exc:
            self.update_badge.set_status("Check Failed", "warning")
            self.status_label.setText(f"Could not check updates: {exc}")
            return

        self._latest_release = rel
        self.latest_label.setText(f"Latest Available: v{rel.latest_version} ({rel.channel})")
        self.notes_view.setPlainText(rel.release_notes)

        if rel.update_available:
            self.update_badge.set_status(f"Update v{rel.latest_version} Available", "success")
            self.install_btn.setEnabled(True)
            self.status_label.setText(
                f"Version v{rel.latest_version} is ready to download and install in-place."
            )
        else:
            self.update_badge.set_status("Up to Date", "purple")
            self.install_btn.setEnabled(False)
            self.status_label.setText("PilotCore is already up to date.")

    def _download_and_install(self) -> None:
        if self._latest_release is None:
            return
        if self._is_training_active():
            QMessageBox.warning(
                self,
                "Training Active",
                "Cannot install updates while a training routine is active. Stop training first.",
            )
            return

        if not confirm_destructive_action(
            self,
            "Download & Install Update",
            f"Download, verify, and install PilotCore v{self._latest_release.latest_version}?\n\n"
            "PilotCore will close briefly while the bundled updater replaces outdated files, "
            "verifies integrity, and relaunches automatically. All user settings and profiles are preserved.",
        ):
            return

        def on_progress(done: int, total: int) -> None:
            if total > 0:
                self.progress_bar.setValue(min(100, int((done / total) * 100)))

        try:
            job_path = self._updater.stage_update(
                self._latest_release, progress_cb=on_progress
            )
            self.progress_bar.setValue(100)
            self._updater.launch_updater_process(job_path)
            self.status_label.setText("Update staged and verified. Closing to apply update...")
            self._on_request_close()
        except Exception as exc:
            QMessageBox.critical(self, "Update Failed", f"Update aborted safely:\n{exc}")
            self.status_label.setText(f"Update failed safely: {exc}")
