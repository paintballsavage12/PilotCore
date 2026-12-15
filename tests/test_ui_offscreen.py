"""Offscreen PySide6 UI verification tests for RunePilotMainWindow and all 11 pages."""

from __future__ import annotations

import os
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from runepilot.ui.main_window import RunePilotMainWindow


def test_main_window_renders_all_11_pages_and_simulator(app_paths, tmp_path: Path) -> None:
    app = QApplication.instance() or QApplication([])
    win = RunePilotMainWindow(paths=app_paths)
    win.show()
    app.processEvents()

    # Verify all 11 left-hand navigation pages exist and render cleanly
    assert len(win.nav_buttons) == 11
    for key in win.nav_buttons:
        win.navigate_to(key)
        app.processEvents()
        assert win.stack.currentWidget() is win.pages[key]

    # Verify honest unavailable statistics before simulator/calibration
    win.navigate_to("dashboard")
    app.processEvents()
    assert win.dashboard_page.card_xp.value_label.text() == "Unavailable"

    # Toggle Simulated RSC Environment and confirm window connects cleanly
    win.dashboard_page.simulator_cb.setChecked(True)
    app.processEvents()
    assert win.window_manager.is_simulated is True
    assert win.engine.get_telemetry().game_connected is True

    # Render an offscreen screenshot to verify layout
    shot_path = tmp_path / "dashboard_preview.png"
    win.grab().save(str(shot_path))
    assert shot_path.exists() and shot_path.stat().st_size > 5000

    # Verify visual region picker dialog instantiates cleanly on a simulated frame
    from runepilot.ui.region_picker import VisualCalibrationPickerDialog

    frame = win.simulator.render_frame()
    dlg = VisualCalibrationPickerDialog(
        title="Select Inventory",
        instruction="Drag a box",
        frame_bgr=frame,
        mode="rect",
    )
    dlg.show()
    app.processEvents()
    assert dlg.confirm_btn.isEnabled() is False
    dlg.close()

    # Verify interactive TutorialDialog navigation and Skip Tutorial behavior
    from runepilot.ui.tutorial_dialog import TUTORIAL_STEPS, TutorialDialog

    tut = TutorialDialog(navigate_cb=win.navigate_to, parent=win)
    tut.show()
    app.processEvents()
    assert tut.step_index == 0
    assert tut.back_btn.isEnabled() is False
    tut.next_btn.click()
    app.processEvents()
    assert tut.step_index == 1
    assert win.stack.currentWidget() is win.pages[TUTORIAL_STEPS[1].target_page]
    tut.skip_top_btn.click()
    app.processEvents()
    assert tut.skipped is True
    assert tut.should_suppress_startup is True

    win.close()
