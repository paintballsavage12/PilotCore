"""Server Calibration Wizard page: window selection, one-click visual region/point pickers, template capture, and accuracy tests."""

from __future__ import annotations

from typing import Callable

from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QFormLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from runepilot.core.models import InteractionPoint, Rect, ServerProfile, TemplateEntry
from runepilot.core.screen_recognition import ScreenRecognition
from runepilot.core.server_profiles import ServerProfileManager
from runepilot.core.window_manager import WindowManager
from runepilot.paths import AppPaths
from runepilot.ui.region_picker import VisualCalibrationPickerDialog
from runepilot.ui.widgets import Card, make_page_header


class CalibrationWizardPage(QWidget):
    """Universal calibration wizard with interactive one-click visual region & point selection."""

    def __init__(
        self,
        paths: AppPaths,
        window_manager: WindowManager,
        recognition: ScreenRecognition,
        profile_manager: ServerProfileManager,
        get_active_profile: Callable[[], ServerProfile | None],
        on_profile_updated: Callable[[ServerProfile], None],
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._paths = paths
        self._window_manager = window_manager
        self._recognition = recognition
        self._profile_manager = profile_manager
        self._get_active_profile = get_active_profile
        self._on_profile_updated = on_profile_updated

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
                "Server Calibration Wizard",
                "Attach your game window, click 'Select on Screen' to visually drag each UI boundary or template, pick interaction spots, and test recognition accuracy before training.",
            )
        )

        # Step 1: Game Window Selection
        step1 = Card()
        s1 = QVBoxLayout(step1)
        s1.setContentsMargins(16, 14, 16, 14)
        s1.addWidget(self._section_label("1. GAME WINDOW SELECTION"))
        w_row = QHBoxLayout()
        self.window_combo = QComboBox()
        self.window_combo.setMinimumWidth(340)
        self.refresh_win_btn = QPushButton("Refresh Windows")
        self.select_win_btn = QPushButton("Attach Selected Window")
        self.select_win_btn.setObjectName("PrimaryButton")
        w_row.addWidget(self.window_combo, stretch=1)
        w_row.addWidget(self.refresh_win_btn)
        w_row.addWidget(self.select_win_btn)
        s1.addLayout(w_row)
        layout.addWidget(step1)

        # Step 2: Core UI Boundaries (with one-click visual picker buttons)
        step2 = Card()
        s2 = QVBoxLayout(step2)
        s2.setContentsMargins(16, 14, 16, 14)
        s2.addWidget(
            self._section_label("2. INTERFACE BOUNDARIES (CLICK 'SELECT ON SCREEN' OR ENTER X, Y, W, H)")
        )
        region_form = QFormLayout()
        region_form.setSpacing(8)

        self.inv_edit = QLineEdit("560, 200, 220, 264")
        self.hp_edit = QLineEdit("560, 24, 200, 22")
        self.bank_edit = QLineEdit("70, 55, 450, 310")
        self.skill_edit = QLineEdit("560, 70, 220, 110")

        self.pick_inv_btn = QPushButton("Select on Screen")
        self.pick_hp_btn = QPushButton("Select on Screen")
        self.pick_bank_btn = QPushButton("Select on Screen")
        self.pick_skill_btn = QPushButton("Select on Screen")

        region_form.addRow(
            "Inventory Boundaries (5x6 grid):",
            self._with_button(self.inv_edit, self.pick_inv_btn),
        )
        region_form.addRow(
            "Health Indicator Region:",
            self._with_button(self.hp_edit, self.pick_hp_btn),
        )
        region_form.addRow(
            "Bank Interface Region:",
            self._with_button(self.bank_edit, self.pick_bank_btn),
        )
        region_form.addRow(
            "Skill Interface Region:",
            self._with_button(self.skill_edit, self.pick_skill_btn),
        )
        s2.addLayout(region_form)

        self.save_regions_btn = QPushButton("Save Region Boundaries to Active Profile")
        self.save_regions_btn.setObjectName("PrimaryButton")
        s2.addWidget(self.save_regions_btn)
        layout.addWidget(step2)

        # Step 3: Capture Resource / NPC / UI Template
        step3 = Card()
        s3 = QVBoxLayout(step3)
        s3.setContentsMargins(16, 14, 16, 14)
        s3.addWidget(self._section_label("3. CAPTURE RESOURCE / NPC / ITEM TEMPLATE"))
        tpl_row = QHBoxLayout()
        self.tpl_name_edit = QLineEdit()
        self.tpl_name_edit.setPlaceholderText("Template name (e.g. copper_rock, npc_goblin)")
        self.tpl_cat_combo = QComboBox()
        self.tpl_cat_combo.addItems(["resource", "npc", "item", "bank", "skill", "ui_unexpected", "death"])
        self.tpl_rect_edit = QLineEdit("90, 110, 44, 44")
        self.pick_tpl_btn = QPushButton("Select on Screen")
        self.capture_tpl_btn = QPushButton("Capture From Game Window")
        self.capture_tpl_btn.setObjectName("PrimaryButton")
        tpl_row.addWidget(self.tpl_name_edit, stretch=2)
        tpl_row.addWidget(self.tpl_cat_combo)
        tpl_row.addWidget(self.tpl_rect_edit, stretch=1)
        tpl_row.addWidget(self.pick_tpl_btn)
        tpl_row.addWidget(self.capture_tpl_btn)
        s3.addLayout(tpl_row)
        layout.addWidget(step3)

        # Step 4: Interaction Locations
        step4 = Card()
        s4 = QVBoxLayout(step4)
        s4.setContentsMargins(16, 14, 16, 14)
        s4.addWidget(self._section_label("4. INTERACTION LOCATIONS (BANK BOOTH, DEPOSIT-ALL, ETC.)"))
        pt_row = QHBoxLayout()
        self.pt_name_edit = QLineEdit()
        self.pt_name_edit.setPlaceholderText("Point name (e.g. bank_booth)")
        self.pt_x_spin = QSpinBox()
        self.pt_x_spin.setRange(0, 4000)
        self.pt_y_spin = QSpinBox()
        self.pt_y_spin.setRange(0, 4000)
        self.pick_pt_btn = QPushButton("Pick Point")
        self.add_pt_btn = QPushButton("Save Interaction Point")
        self.add_pt_btn.setObjectName("PrimaryButton")
        pt_row.addWidget(self.pt_name_edit, stretch=1)
        pt_row.addWidget(QLabel("X:"))
        pt_row.addWidget(self.pt_x_spin)
        pt_row.addWidget(QLabel("Y:"))
        pt_row.addWidget(self.pt_y_spin)
        pt_row.addWidget(self.pick_pt_btn)
        pt_row.addWidget(self.add_pt_btn)
        s4.addLayout(pt_row)
        layout.addWidget(step4)

        # Step 5: Recognition Accuracy Test
        step5 = Card()
        s5 = QVBoxLayout(step5)
        s5.setContentsMargins(16, 14, 16, 14)
        s5_top = QHBoxLayout()
        s5_top.addWidget(self._section_label("5. TEST RECOGNITION ACCURACY (SAFE READ-ONLY CHECK)"))
        s5_top.addStretch()
        self.test_rec_btn = QPushButton("Run Recognition Accuracy Test")
        self.test_rec_btn.setObjectName("SuccessButton")
        s5_top.addWidget(self.test_rec_btn)
        s5.addLayout(s5_top)

        self.results_table = QTableWidget(0, 4)
        self.results_table.setHorizontalHeaderLabels(["Template", "Category", "Confidence", "Result"])
        self.results_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.results_table.setMinimumHeight(170)
        s5.addWidget(self.results_table)
        layout.addWidget(step5)

        layout.addStretch()
        scroll.setWidget(host)
        outer.addWidget(scroll)

        # Wire signals
        self.refresh_win_btn.clicked.connect(self.refresh_windows)
        self.select_win_btn.clicked.connect(self._attach_selected_window)
        self.save_regions_btn.clicked.connect(self._save_regions)
        self.capture_tpl_btn.clicked.connect(self._capture_template)
        self.add_pt_btn.clicked.connect(self._save_interaction_point)
        self.test_rec_btn.clicked.connect(self._run_accuracy_test)

        # Visual picker buttons
        self.pick_inv_btn.clicked.connect(
            lambda: self._pick_region_into(
                self.inv_edit,
                "Select Inventory Boundaries",
                "Click and drag a box around your entire 30-slot RSC inventory grid.",
            )
        )
        self.pick_hp_btn.clicked.connect(
            lambda: self._pick_region_into(
                self.hp_edit,
                "Select Health Indicator Region",
                "Click and drag a box tightly around your character's health bar.",
            )
        )
        self.pick_bank_btn.clicked.connect(
            lambda: self._pick_region_into(
                self.bank_edit,
                "Select Bank Interface Region",
                "Open your bank in-game, click 'Refresh Capture' if needed, then drag a box around the bank window.",
            )
        )
        self.pick_skill_btn.clicked.connect(
            lambda: self._pick_region_into(
                self.skill_edit,
                "Select Skill Interface Region",
                "Click and drag a box around your RSC skill/stats panel.",
            )
        )
        self.pick_tpl_btn.clicked.connect(
            lambda: self._pick_region_into(
                self.tpl_rect_edit,
                "Select Resource / NPC / Item Template",
                "Click and drag a tight box around the ore rock, tree, fishing spot, NPC, or inventory item to capture.",
            )
        )
        self.pick_pt_btn.clicked.connect(self._pick_interaction_point)

        self.refresh()

    @staticmethod
    def _section_label(text: str) -> QLabel:
        lbl = QLabel(text)
        lbl.setObjectName("CardTitle")
        return lbl

    @staticmethod
    def _with_button(line_edit: QLineEdit, button: QPushButton) -> QWidget:
        row = QWidget()
        row.setStyleSheet("background: transparent;")
        hb = QHBoxLayout(row)
        hb.setContentsMargins(0, 0, 0, 0)
        hb.setSpacing(8)
        hb.addWidget(line_edit, stretch=1)
        hb.addWidget(button)
        return row

    @staticmethod
    def _parse_rect(text: str) -> Rect | None:
        try:
            parts = [int(p.strip()) for p in text.split(",")]
            if len(parts) != 4:
                return None
            r = Rect(*parts)
            return r if r.is_valid() else None
        except ValueError:
            return None

    def _capture_active_frame(self):
        win = self._window_manager.get_active_window()
        if win is None:
            handle = self.window_combo.currentData()
            if handle is not None:
                self._window_manager.select_window(int(handle))
                win = self._window_manager.get_active_window()
        if win is None:
            return None
        return self._recognition.capture_window(win)

    def _pick_region_into(
        self, target_edit: QLineEdit, title: str, instruction: str
    ) -> None:
        frame = self._capture_active_frame()
        if frame is None:
            QMessageBox.warning(
                self,
                "No Game Window Captured",
                "Attach your game window in Step 1 first (or enable the Simulated RSC Environment on the Dashboard).",
            )
            return

        dlg = VisualCalibrationPickerDialog(
            title=title,
            instruction=instruction,
            frame_bgr=frame,
            mode="rect",
            recapture_cb=self._capture_active_frame,
            parent=self,
        )
        if dlg.exec() == QDialog.DialogCode.Accepted and dlg.selected_rect is not None:
            r = dlg.selected_rect
            target_edit.setText(f"{r.x}, {r.y}, {r.width}, {r.height}")

    def _pick_interaction_point(self) -> None:
        frame = self._capture_active_frame()
        if frame is None:
            QMessageBox.warning(
                self,
                "No Game Window Captured",
                "Attach your game window in Step 1 first (or enable the Simulated RSC Environment on the Dashboard).",
            )
            return

        dlg = VisualCalibrationPickerDialog(
            title="Pick Interaction Point",
            instruction="Click directly on the bank booth, Deposit-All button, or interaction spot in the captured game window.",
            frame_bgr=frame,
            mode="point",
            recapture_cb=self._capture_active_frame,
            parent=self,
        )
        if dlg.exec() == QDialog.DialogCode.Accepted and dlg.selected_point is not None:
            px, py = dlg.selected_point
            self.pt_x_spin.setValue(px)
            self.pt_y_spin.setValue(py)

    def refresh_windows(self) -> None:
        self.window_combo.clear()
        for win in self._window_manager.list_windows():
            # Skip PilotCore / RunePilot's own window so users don't accidentally attach to itself
            if not win.is_simulated and (
                win.title.startswith("RunePilot")
                or win.title.startswith("Pilot Core")
                or win.title.startswith("PilotCore")
            ):
                continue
            self.window_combo.addItem(
                f"{win.title} ({win.bounds.width}x{win.bounds.height})", win.handle
            )
        if self.window_combo.count() == 0:
            self.window_combo.addItem(
                "No game windows detected (launch your RSC client or enable Simulator)", None
            )

    def refresh(self) -> None:
        self.refresh_windows()
        prof = self._get_active_profile()
        if prof is None:
            return
        if prof.inventory_region:
            r = prof.inventory_region
            self.inv_edit.setText(f"{r.x}, {r.y}, {r.width}, {r.height}")
        if prof.health_region:
            r = prof.health_region
            self.hp_edit.setText(f"{r.x}, {r.y}, {r.width}, {r.height}")
        if prof.bank_region:
            r = prof.bank_region
            self.bank_edit.setText(f"{r.x}, {r.y}, {r.width}, {r.height}")
        if prof.skill_interface_region:
            r = prof.skill_interface_region
            self.skill_edit.setText(f"{r.x}, {r.y}, {r.width}, {r.height}")

    def _attach_selected_window(self) -> None:
        handle = self.window_combo.currentData()
        if handle is None:
            QMessageBox.warning(self, "No Window", "No selectable game window found.")
            return
        self._window_manager.select_window(int(handle))
        win = self._window_manager.get_active_window()
        prof = self._get_active_profile()
        if win and prof:
            prof.window_title_pattern = win.title
            self._profile_manager.save_profile(prof)
            self._on_profile_updated(prof)
            QMessageBox.information(self, "Window Attached", f"Attached to '{win.title}'.")

    def _save_regions(self) -> None:
        prof = self._get_active_profile()
        if prof is None:
            QMessageBox.warning(self, "No Profile", "Select an active server profile first.")
            return
        inv = self._parse_rect(self.inv_edit.text())
        hp = self._parse_rect(self.hp_edit.text())
        bank = self._parse_rect(self.bank_edit.text())
        skill = self._parse_rect(self.skill_edit.text())
        if not all((inv, hp, bank, skill)):
            QMessageBox.warning(self, "Invalid Coordinates", "Each region must be formatted as: x, y, width, height")
            return
        prof.inventory_region = inv
        prof.health_region = hp
        prof.bank_region = bank
        prof.skill_interface_region = skill
        self._profile_manager.save_profile(prof)
        self._on_profile_updated(prof)
        QMessageBox.information(self, "Saved", "Saved calibrated UI boundaries to active server profile.")

    def _capture_template(self) -> None:
        prof = self._get_active_profile()
        win = self._window_manager.get_active_window()
        if prof is None or win is None:
            QMessageBox.warning(self, "Unavailable", "Attach a game window and select a server profile first.")
            return
        name = self.tpl_name_edit.text().strip()
        rect = self._parse_rect(self.tpl_rect_edit.text())
        if not name or rect is None:
            QMessageBox.warning(self, "Invalid Input", "Provide a template name and valid x, y, width, height.")
            return
        frame = self._recognition.capture_window(win)
        if frame is None:
            QMessageBox.warning(self, "Capture Failed", "Could not capture the selected game window.")
            return
        dest = self._paths.calibration_images_dir / prof.profile_id / f"{name}.png"
        self._recognition.save_region_template(frame, rect, dest)
        prof.templates[name] = TemplateEntry(
            name=name,
            category=self.tpl_cat_combo.currentText(),
            image_path=str(dest),
            confidence_threshold=prof.min_confidence,
        )
        self._recognition.clear_cache()
        self._profile_manager.save_profile(prof)
        self._on_profile_updated(prof)
        QMessageBox.information(self, "Template Captured", f"Saved template '{name}' to {dest}.")

    def _save_interaction_point(self) -> None:
        prof = self._get_active_profile()
        if prof is None:
            return
        name = self.pt_name_edit.text().strip()
        if not name:
            QMessageBox.warning(self, "Invalid Input", "Enter a name for the interaction point.")
            return
        prof.interaction_points[name] = InteractionPoint(
            name=name, x=self.pt_x_spin.value(), y=self.pt_y_spin.value()
        )
        self._profile_manager.save_profile(prof)
        self._on_profile_updated(prof)
        QMessageBox.information(self, "Saved", f"Saved interaction point '{name}'.")

    def _run_accuracy_test(self) -> None:
        prof = self._get_active_profile()
        win = self._window_manager.get_active_window()
        if prof is None or win is None:
            QMessageBox.warning(
                self,
                "Cannot Test",
                "Attach a game window (or enable Simulated Mode on Dashboard) and select a server profile.",
            )
            return
        frame = self._recognition.capture_window(win)
        if frame is None:
            QMessageBox.warning(self, "Capture Failed", "Could not capture game window.")
            return
        results = self._recognition.test_profile_recognition(frame, prof)
        self.results_table.setRowCount(len(results))
        for idx, row in enumerate(results):
            self.results_table.setItem(idx, 0, QTableWidgetItem(str(row["name"])))
            self.results_table.setItem(idx, 1, QTableWidgetItem(str(row["category"])))
            self.results_table.setItem(idx, 2, QTableWidgetItem(f"{float(row['confidence']):.1%}"))
            self.results_table.setItem(idx, 3, QTableWidgetItem(str(row["status"])))
