"""Server Profiles page: universal multi-server management, import/export, and permission checks."""

from __future__ import annotations

from pathlib import Path
from typing import Callable

from PySide6.QtWidgets import (
    QCheckBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from runepilot.core.models import ServerProfile
from runepilot.core.server_profiles import ServerProfileManager
from runepilot.ui.widgets import (
    Card,
    StatusBadge,
    confirm_destructive_action,
    make_page_header,
)


class ServerProfilesPage(QWidget):
    """Create, edit, switch, import, and export universal RSC private server profiles."""

    def __init__(
        self,
        profile_manager: ServerProfileManager,
        on_profile_activated: Callable[[ServerProfile], None],
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._manager = profile_manager
        self._on_activated = on_profile_activated
        self._profiles: list[ServerProfile] = []
        self._selected: ServerProfile | None = None

        root = QVBoxLayout(self)
        root.setContentsMargins(20, 18, 20, 18)
        root.setSpacing(12)

        root.addWidget(
            make_page_header(
                "Server Profiles",
                "Manage multiple RuneScape Classic-style private server profiles. RunePilot never hardcodes a single server.",
            )
        )

        body = QHBoxLayout()
        body.setSpacing(14)

        # Left list card
        left_card = Card()
        left_card.setFixedWidth(290)
        left_layout = QVBoxLayout(left_card)
        left_layout.setContentsMargins(12, 12, 12, 12)
        left_layout.setSpacing(8)
        lbl = QLabel("SAVED SERVER PROFILES")
        lbl.setObjectName("CardTitle")
        left_layout.addWidget(lbl)

        self.profile_list = QListWidget()
        self.profile_list.currentRowChanged.connect(self._on_row_selected)
        left_layout.addWidget(self.profile_list)

        btn_grid = QHBoxLayout()
        self.new_btn = QPushButton("New Profile")
        self.new_btn.setObjectName("PrimaryButton")
        self.import_btn = QPushButton("Import")
        self.export_btn = QPushButton("Export")
        btn_grid.addWidget(self.new_btn)
        btn_grid.addWidget(self.import_btn)
        btn_grid.addWidget(self.export_btn)
        left_layout.addLayout(btn_grid)
        body.addWidget(left_card)

        # Right details card
        right_card = Card()
        right_layout = QVBoxLayout(right_card)
        right_layout.setContentsMargins(16, 14, 16, 14)
        right_layout.setSpacing(10)

        top = QHBoxLayout()
        self.detail_title = QLabel("Select a Server Profile")
        self.detail_title.setStyleSheet("font-size: 16px; font-weight: 700; background: transparent;")
        self.cal_badge = StatusBadge("Uncalibrated", "warning")
        top.addWidget(self.detail_title)
        top.addStretch()
        top.addWidget(self.cal_badge)
        right_layout.addLayout(top)

        form = QFormLayout()
        form.setSpacing(10)
        self.name_edit = QLineEdit()
        self.window_pattern_edit = QLineEdit()
        self.window_pattern_edit.setPlaceholderText("e.g. OpenRSC, RSC Preservation, etc.")
        self.desc_edit = QTextEdit()
        self.desc_edit.setMaximumHeight(90)
        self.permission_cb = QCheckBox(
            "I confirm this private server explicitly permits automation."
        )
        form.addRow("Server Name:", self.name_edit)
        form.addRow("Window Title Pattern:", self.window_pattern_edit)
        form.addRow("Notes / Mechanics:", self.desc_edit)
        form.addRow("Safety Policy:", self.permission_cb)
        right_layout.addLayout(form)

        self.summary_label = QLabel("")
        self.summary_label.setObjectName("PageSubtitle")
        self.summary_label.setWordWrap(True)
        right_layout.addWidget(self.summary_label)

        actions = QHBoxLayout()
        self.activate_btn = QPushButton("Set as Active Profile")
        self.activate_btn.setObjectName("SuccessButton")
        self.save_btn = QPushButton("Save Changes")
        self.save_btn.setObjectName("PrimaryButton")
        self.delete_btn = QPushButton("Delete Profile")
        self.delete_btn.setObjectName("DangerButton")
        actions.addWidget(self.activate_btn)
        actions.addWidget(self.save_btn)
        actions.addWidget(self.delete_btn)
        actions.addStretch()
        right_layout.addLayout(actions)
        right_layout.addStretch()

        body.addWidget(right_card, stretch=1)
        root.addLayout(body)

        self.new_btn.clicked.connect(self._create_new)
        self.save_btn.clicked.connect(self._save_selected)
        self.activate_btn.clicked.connect(self._activate_selected)
        self.delete_btn.clicked.connect(self._delete_selected)
        self.import_btn.clicked.connect(self._import_profile)
        self.export_btn.clicked.connect(self._export_profile)

        self.refresh()

    def refresh(self, select_id: str | None = None) -> None:
        self._profiles = self._manager.list_profiles()
        self.profile_list.blockSignals(True)
        self.profile_list.clear()
        target_row = 0
        for idx, p in enumerate(self._profiles):
            item = QListWidgetItem(f"{p.name} [{p.calibration_status().value}]")
            self.profile_list.addItem(item)
            if select_id and p.profile_id == select_id:
                target_row = idx
        self.profile_list.blockSignals(False)
        if self._profiles:
            self.profile_list.setCurrentRow(target_row)
            self._on_row_selected(target_row)

    def _on_row_selected(self, row: int) -> None:
        if not (0 <= row < len(self._profiles)):
            self._selected = None
            return
        p = self._profiles[row]
        self._selected = p
        self.detail_title.setText(p.name)
        status = p.calibration_status()
        tone = "success" if status.value in ("Calibrated", "Simulated (Verified)") else "warning"
        self.cal_badge.set_status(status.value, tone)
        self.name_edit.setText(p.name)
        self.window_pattern_edit.setText(p.window_title_pattern)
        self.desc_edit.setPlainText(p.description)
        self.permission_cb.setChecked(p.automation_permitted_acknowledged)
        missing = p.missing_core_calibrations()
        self.summary_label.setText(
            f"Templates captured: {len(p.templates)} | Interaction points: {len(p.interaction_points)} | "
            + (f"Missing core calibrations: {', '.join(missing)}" if missing else "All core regions calibrated.")
        )

    def _create_new(self) -> None:
        prof = ServerProfile(name="New Private Server")
        self._manager.save_profile(prof)
        self.refresh(select_id=prof.profile_id)

    def _save_selected(self) -> None:
        if self._selected is None:
            return
        self._selected.name = self.name_edit.text().strip() or "Untitled Server"
        self._selected.window_title_pattern = self.window_pattern_edit.text().strip()
        self._selected.description = self.desc_edit.toPlainText().strip()
        self._selected.automation_permitted_acknowledged = self.permission_cb.isChecked()
        self._manager.save_profile(self._selected)
        self.refresh(select_id=self._selected.profile_id)
        QMessageBox.information(self, "Saved", f"Saved server profile '{self._selected.name}'.")

    def _activate_selected(self) -> None:
        if self._selected is None:
            return
        self._save_selected()
        self._on_activated(self._selected)

    def _delete_selected(self) -> None:
        if self._selected is None:
            return
        if not confirm_destructive_action(
            self,
            "Delete Server Profile",
            f"Permanently delete server profile '{self._selected.name}'?",
        ):
            return
        self._manager.delete_profile(self._selected.profile_id)
        self.refresh()

    def _export_profile(self) -> None:
        if self._selected is None:
            return
        path, _ = QFileDialog.getSaveFileName(
            self, "Export Server Profile", f"{self._selected.profile_id}.json", "JSON (*.json)"
        )
        if not path:
            return
        self._manager.export_profile(self._selected.profile_id, Path(path))
        QMessageBox.information(self, "Exported", f"Exported profile bundle to:\n{path}")

    def _import_profile(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "Import Server Profile", "", "JSON (*.json)"
        )
        if not path:
            return
        try:
            prof = self._manager.import_profile(Path(path))
            self.refresh(select_id=prof.profile_id)
            QMessageBox.information(self, "Imported", f"Imported server profile '{prof.name}'.")
        except Exception as exc:
            QMessageBox.warning(self, "Import Failed", str(exc))
