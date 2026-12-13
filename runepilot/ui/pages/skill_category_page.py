"""Modular skill configuration page supporting Combat, Gathering, Production, and Other Skills."""

from __future__ import annotations

from typing import Callable

from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from runepilot.core.config_manager import ConfigManager
from runepilot.core.models import ServerProfile, SkillCategory, TrainingConfig
from runepilot.skills import SkillRegistry
from runepilot.skills.base import BaseSkillModule
from runepilot.ui.theme import PALETTE
from runepilot.ui.widgets import (
    Card,
    StatusBadge,
    confirm_destructive_action,
    make_page_header,
)


class SkillCategoryPage(QWidget):
    """Displays all skills in a category with full TrainingConfig editor and profile management."""

    def __init__(
        self,
        category: SkillCategory,
        registry: SkillRegistry,
        config_manager: ConfigManager,
        get_active_profile: Callable[[], ServerProfile | None],
        on_start_skill: Callable[[TrainingConfig], None],
        on_add_to_queue: Callable[[TrainingConfig], None],
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._category = category
        self._registry = registry
        self._config_manager = config_manager
        self._get_active_profile = get_active_profile
        self._on_start_skill = on_start_skill
        self._on_add_to_queue = on_add_to_queue
        self._skills = registry.by_category(category)
        self._current_skill: BaseSkillModule = self._skills[0]

        root = QVBoxLayout(self)
        root.setContentsMargins(20, 18, 20, 18)
        root.setSpacing(12)

        root.addWidget(
            make_page_header(
                f"{category.value} Skills",
                f"Configure independent training routines, safety thresholds, and saved profiles for {category.value} skills.",
            )
        )

        body = QHBoxLayout()
        body.setSpacing(14)

        # Left column: skills in this category
        left_card = Card()
        left_card.setFixedWidth(220)
        left_layout = QVBoxLayout(left_card)
        left_layout.setContentsMargins(12, 12, 12, 12)
        left_layout.setSpacing(8)
        lbl = QLabel("SKILLS")
        lbl.setObjectName("CardTitle")
        left_layout.addWidget(lbl)

        self.skill_list = QListWidget()
        for sk in self._skills:
            item = QListWidgetItem(sk.display_name)
            item.setData(100, sk.skill_id)
            self.skill_list.addItem(item)
        self.skill_list.currentRowChanged.connect(self._on_skill_selected)
        left_layout.addWidget(self.skill_list)
        body.addWidget(left_card)

        # Right column: scrollable configuration form
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        form_host = QWidget()
        form_vbox = QVBoxLayout(form_host)
        form_vbox.setContentsMargins(0, 0, 4, 0)
        form_vbox.setSpacing(12)

        # Skill overview & honest calibration banner
        self.info_card = Card()
        info_layout = QVBoxLayout(self.info_card)
        info_layout.setContentsMargins(16, 14, 16, 14)
        info_layout.setSpacing(6)

        top_row = QHBoxLayout()
        self.skill_title = QLabel("")
        self.skill_title.setStyleSheet("font-size: 16px; font-weight: 700; background: transparent;")
        self.status_badge = StatusBadge("Calibration Check", "warning")
        top_row.addWidget(self.skill_title)
        top_row.addStretch()
        top_row.addWidget(self.status_badge)
        info_layout.addLayout(top_row)

        self.skill_desc = QLabel("")
        self.skill_desc.setObjectName("PageSubtitle")
        self.skill_desc.setWordWrap(True)
        info_layout.addWidget(self.skill_desc)

        self.calibration_banner = QFrame()
        self.calibration_banner.setObjectName("BannerWarning")
        cb_layout = QVBoxLayout(self.calibration_banner)
        cb_layout.setContentsMargins(12, 8, 12, 8)
        self.calibration_label = QLabel("")
        self.calibration_label.setWordWrap(True)
        self.calibration_label.setStyleSheet(f"color: {PALETTE['warning']}; background: transparent;")
        cb_layout.addWidget(self.calibration_label)
        info_layout.addWidget(self.calibration_banner)
        form_vbox.addWidget(self.info_card)

        # Saved profiles bar
        prof_card = Card()
        prof_row = QHBoxLayout(prof_card)
        prof_row.setContentsMargins(14, 10, 14, 10)
        prof_row.addWidget(QLabel("Saved Profile:"))
        self.saved_profiles_combo = QComboBox()
        self.saved_profiles_combo.setMinimumWidth(200)
        prof_row.addWidget(self.saved_profiles_combo)
        self.load_profile_btn = QPushButton("Load")
        self.save_profile_btn = QPushButton("Save Profile")
        self.save_profile_btn.setObjectName("PrimaryButton")
        self.delete_profile_btn = QPushButton("Delete")
        self.delete_profile_btn.setObjectName("DangerButton")
        prof_row.addWidget(self.load_profile_btn)
        prof_row.addWidget(self.save_profile_btn)
        prof_row.addWidget(self.delete_profile_btn)
        prof_row.addStretch()
        form_vbox.addWidget(prof_card)

        # Training configuration form card
        cfg_card = Card()
        form = QFormLayout(cfg_card)
        form.setContentsMargins(16, 14, 16, 14)
        form.setSpacing(10)

        self.profile_name_edit = QLineEdit()
        self.method_combo = QComboBox()
        self.current_level_spin = QSpinBox()
        self.current_level_spin.setRange(1, 98)
        self.target_level_spin = QSpinBox()
        self.target_level_spin.setRange(2, 99)
        self.location_edit = QLineEdit()
        self.resource_edit = QLineEdit()
        self.bank_location_edit = QLineEdit()
        self.equipment_edit = QLineEdit()
        self.supplies_edit = QLineEdit()
        self.food_edit = QLineEdit()
        self.min_hp_spin = QSpinBox()
        self.min_hp_spin.setRange(10, 95)
        self.min_hp_spin.setSuffix("%")
        self.max_duration_spin = QSpinBox()
        self.max_duration_spin.setRange(1, 1440)
        self.max_duration_spin.setSuffix(" min")
        self.interval_spin = QSpinBox()
        self.interval_spin.setRange(200, 15000)
        self.interval_spin.setSingleStep(100)
        self.interval_spin.setSuffix(" ms")

        form.addRow("Profile Name:", self.profile_name_edit)
        form.addRow("Training Method:", self.method_combo)
        form.addRow("Current Level:", self.current_level_spin)
        form.addRow("Target Level:", self.target_level_spin)
        form.addRow("Training Location:", self.location_edit)
        form.addRow("Resource / Target:", self.resource_edit)
        form.addRow("Banking Location:", self.bank_location_edit)
        form.addRow("Required Equipment (comma-sep):", self.equipment_edit)
        form.addRow("Required Supplies (e.g. Food:15):", self.supplies_edit)
        form.addRow("Food Type:", self.food_edit)
        form.addRow("Minimum Health Threshold:", self.min_hp_spin)
        form.addRow("Max Training Duration:", self.max_duration_spin)
        form.addRow("Action Interval:", self.interval_spin)

        # Behavior & stopping conditions
        self.enable_banking_cb = QCheckBox("Enable Automatic Banking when inventory is full/empty")
        self.drop_full_cb = QCheckBox("Drop gathered items when inventory is full (if banking disabled)")
        self.stop_target_cb = QCheckBox("Stop automatically when target level is reached")
        self.stop_supplies_cb = QCheckBox("Stop automatically when required supplies are depleted")
        self.stop_confidence_cb = QCheckBox("Stop automatically when recognition confidence is low")
        self.stop_death_cb = QCheckBox("Stop automatically when character death is detected")
        self.stop_unexpected_cb = QCheckBox("Stop automatically when unexpected interfaces appear")
        self.manual_prep_cb = QCheckBox("Pause Training Queue before this task for manual preparation")

        for cb in (
            self.enable_banking_cb,
            self.drop_full_cb,
            self.stop_target_cb,
            self.stop_supplies_cb,
            self.stop_confidence_cb,
            self.stop_death_cb,
            self.stop_unexpected_cb,
            self.manual_prep_cb,
        ):
            form.addRow("", cb)

        form_vbox.addWidget(cfg_card)

        # Action footer
        action_row = QHBoxLayout()
        self.start_btn = QPushButton("Start This Skill Routine")
        self.start_btn.setObjectName("SuccessButton")
        self.start_btn.setMinimumHeight(38)
        self.queue_btn = QPushButton("Add to Training Queue")
        self.queue_btn.setObjectName("PrimaryButton")
        self.queue_btn.setMinimumHeight(38)
        action_row.addWidget(self.start_btn)
        action_row.addWidget(self.queue_btn)
        action_row.addStretch()
        form_vbox.addLayout(action_row)
        form_vbox.addStretch()

        scroll.setWidget(form_host)
        body.addWidget(scroll, stretch=1)
        root.addLayout(body)

        # Signals
        self.load_profile_btn.clicked.connect(self._load_selected_profile)
        self.save_profile_btn.clicked.connect(self._save_current_profile)
        self.delete_profile_btn.clicked.connect(self._delete_selected_profile)
        self.start_btn.clicked.connect(self._emit_start)
        self.queue_btn.clicked.connect(self._emit_queue)
        self.method_combo.currentIndexChanged.connect(self._refresh_calibration_banner)

        self.skill_list.setCurrentRow(0)

    def _on_skill_selected(self, row: int) -> None:
        if not (0 <= row < len(self._skills)):
            return
        self._current_skill = self._skills[row]
        self.skill_title.setText(self._current_skill.display_name)
        self.skill_desc.setText(self._current_skill.description)

        self.method_combo.blockSignals(True)
        self.method_combo.clear()
        for m in self._current_skill.available_methods():
            self.method_combo.addItem(m.label, m.method_id)
        self.method_combo.blockSignals(False)

        self._apply_config_to_form(self._current_skill.default_config())
        self._reload_saved_profiles()
        self._refresh_calibration_banner()

    def _reload_saved_profiles(self) -> None:
        self.saved_profiles_combo.clear()
        profiles = self._config_manager.list_training_profiles(self._current_skill.skill_id)
        for p in profiles:
            self.saved_profiles_combo.addItem(
                f"{p.profile_name} (Lvl {p.current_level}->{p.target_level})", p.config_id
            )

    def _apply_config_to_form(self, cfg: TrainingConfig) -> None:
        self.profile_name_edit.setText(cfg.profile_name)
        idx = self.method_combo.findData(cfg.training_method)
        if idx >= 0:
            self.method_combo.setCurrentIndex(idx)
        self.current_level_spin.setValue(cfg.current_level)
        self.target_level_spin.setValue(max(cfg.current_level + 1, cfg.target_level))
        self.location_edit.setText(cfg.training_location)
        self.resource_edit.setText(cfg.resource_type)
        self.bank_location_edit.setText(cfg.bank_location)
        self.equipment_edit.setText(", ".join(cfg.required_equipment))
        self.supplies_edit.setText(
            ", ".join(f"{k}:{v}" for k, v in cfg.required_supplies.items())
        )
        self.food_edit.setText(cfg.food_type)
        self.min_hp_spin.setValue(cfg.min_health_percent)
        self.max_duration_spin.setValue(cfg.max_duration_minutes)
        self.interval_spin.setValue(cfg.action_interval_ms)
        self.enable_banking_cb.setChecked(cfg.enable_banking)
        self.drop_full_cb.setChecked(cfg.drop_when_full)
        self.stop_target_cb.setChecked(cfg.stop_on_target_level)
        self.stop_supplies_cb.setChecked(cfg.stop_on_supplies_depleted)
        self.stop_confidence_cb.setChecked(cfg.stop_on_low_confidence)
        self.stop_death_cb.setChecked(cfg.stop_on_death)
        self.stop_unexpected_cb.setChecked(cfg.stop_on_unexpected_interface)
        self.manual_prep_cb.setChecked(cfg.requires_manual_prep)

    def build_config_from_form(self) -> TrainingConfig:
        supplies: dict[str, int] = {}
        for chunk in self.supplies_edit.text().split(","):
            chunk = chunk.strip()
            if not chunk:
                continue
            if ":" in chunk:
                k, v = chunk.split(":", 1)
                try:
                    supplies[k.strip()] = max(0, int(v.strip()))
                except ValueError:
                    supplies[k.strip()] = 1
            else:
                supplies[chunk] = 1

        return TrainingConfig(
            profile_name=self.profile_name_edit.text().strip()
            or f"{self._current_skill.display_name} Profile",
            skill_id=self._current_skill.skill_id,
            current_level=self.current_level_spin.value(),
            target_level=self.target_level_spin.value(),
            training_method=str(self.method_combo.currentData() or ""),
            training_location=self.location_edit.text().strip() or "Configured Spot",
            resource_type=self.resource_edit.text().strip(),
            bank_location=self.bank_location_edit.text().strip() or "Nearest Bank",
            enable_banking=self.enable_banking_cb.isChecked(),
            drop_when_full=self.drop_full_cb.isChecked(),
            required_equipment=[
                e.strip() for e in self.equipment_edit.text().split(",") if e.strip()
            ],
            required_supplies=supplies,
            food_type=self.food_edit.text().strip() or "Lobster",
            min_health_percent=self.min_hp_spin.value(),
            max_duration_minutes=self.max_duration_spin.value(),
            action_interval_ms=self.interval_spin.value(),
            stop_on_target_level=self.stop_target_cb.isChecked(),
            stop_on_supplies_depleted=self.stop_supplies_cb.isChecked(),
            stop_on_low_confidence=self.stop_confidence_cb.isChecked(),
            stop_on_death=self.stop_death_cb.isChecked(),
            stop_on_unexpected_interface=self.stop_unexpected_cb.isChecked(),
            requires_manual_prep=self.manual_prep_cb.isChecked(),
        )

    def _refresh_calibration_banner(self) -> None:
        profile = self._get_active_profile()
        cfg = self.build_config_from_form()
        if profile is None:
            self.status_badge.set_status("No Server Profile", "error")
            self.calibration_banner.setObjectName("BannerWarning")
            self.calibration_label.setText(
                "No server profile selected. Select or calibrate a server profile before running."
            )
            return

        missing = self._current_skill.missing_calibrations(profile, cfg)
        if not missing:
            label = "Simulated Ready" if profile.is_simulated_profile else "Calibrated"
            self.status_badge.set_status(label, "success")
            self.calibration_banner.setObjectName("BannerSuccess")
            self.calibration_label.setStyleSheet(
                f"color: {PALETTE['success']}; background: transparent;"
            )
            self.calibration_label.setText(
                f"Required templates and regions are present in '{profile.name}'. "
                "Verify recognition in Test Mode before enabling live input."
            )
        else:
            self.status_badge.set_status("Calibration Required", "warning")
            self.calibration_banner.setObjectName("BannerWarning")
            self.calibration_label.setStyleSheet(
                f"color: {PALETTE['warning']}; background: transparent;"
            )
            self.calibration_label.setText(
                f"Server-specific calibration required for '{profile.name}': "
                + ", ".join(missing)
            )
        self.calibration_banner.style().unpolish(self.calibration_banner)
        self.calibration_banner.style().polish(self.calibration_banner)

    def _load_selected_profile(self) -> None:
        cid = self.saved_profiles_combo.currentData()
        if not cid:
            return
        cfg = self._config_manager.load_training_profile(str(cid))
        if cfg:
            self._apply_config_to_form(cfg)
            self._refresh_calibration_banner()

    def _save_current_profile(self) -> None:
        cfg = self.build_config_from_form()
        try:
            self._config_manager.save_training_profile(cfg)
        except ValueError as exc:
            QMessageBox.warning(self, "Validation Error", str(exc))
            return
        self._reload_saved_profiles()
        QMessageBox.information(
            self, "Profile Saved", f"Saved training profile '{cfg.profile_name}'."
        )

    def _delete_selected_profile(self) -> None:
        cid = self.saved_profiles_combo.currentData()
        if not cid:
            return
        if not confirm_destructive_action(
            self,
            "Delete Training Profile",
            "Permanently delete the selected saved training profile?",
        ):
            return
        self._config_manager.delete_training_profile(str(cid))
        self._reload_saved_profiles()

    def _emit_start(self) -> None:
        cfg = self.build_config_from_form()
        errors = cfg.validate()
        if errors:
            QMessageBox.warning(self, "Invalid Configuration", "\n".join(errors))
            return
        self._on_start_skill(cfg)

    def _emit_queue(self) -> None:
        cfg = self.build_config_from_form()
        errors = cfg.validate()
        if errors:
            QMessageBox.warning(self, "Invalid Configuration", "\n".join(errors))
            return
        self._on_add_to_queue(cfg)
        QMessageBox.information(
            self,
            "Added to Training Queue",
            f"Queued {self._current_skill.display_name} (Lvl {cfg.current_level} -> {cfg.target_level}).",
        )

    def refresh(self) -> None:
        self._refresh_calibration_banner()
