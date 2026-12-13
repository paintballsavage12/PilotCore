"""Tests for configuration, server profiles, OpenCV screen recognition, and input safety."""

from __future__ import annotations

from pathlib import Path

import pytest

from runepilot.assets import ensure_brand_assets
from runepilot.core.config_manager import ConfigManager
from runepilot.core.hotkey_manager import HotkeyManager
from runepilot.core.models import (
    AppSettings,
    HotkeyConfig,
    TemplateEntry,
    TrainingConfig,
)
from runepilot.core.server_profiles import ServerProfileManager
from runepilot.paths import cleanup_temp_files


def test_brand_assets_generated(tmp_path: Path) -> None:
    assets = ensure_brand_assets(tmp_path)
    assert assets["svg"].exists()
    assert assets["png"].exists()
    assert assets["ico"].exists()
    assert assets["ico"].stat().st_size > 1000


def test_config_and_training_profile_roundtrip(app_paths) -> None:
    mgr = ConfigManager(app_paths)
    settings = AppSettings(
        github_repo="acme/runepilot",
        update_channel="beta",
        auto_download_updates=True,
    )
    mgr.save_settings(settings)
    loaded = mgr.load_settings()
    assert loaded.github_repo == "acme/runepilot"
    assert loaded.update_channel == "beta"
    assert loaded.auto_download_updates is True

    tc = TrainingConfig(
        profile_name="Coal Mining",
        skill_id="mining",
        current_level=30,
        target_level=70,
        resource_type="Coal",
    )
    mgr.save_training_profile(tc)
    profiles = mgr.list_training_profiles("mining")
    assert len(profiles) == 1
    assert profiles[0].profile_name == "Coal Mining"


def test_server_profile_export_import(sim_stack, tmp_path: Path) -> None:
    prof_mgr: ServerProfileManager = sim_stack["profile_manager"]
    prof = sim_stack["profile"]
    export_file = tmp_path / "exported_server.json"
    prof_mgr.export_profile(prof.profile_id, export_file)
    assert export_file.exists()

    # Delete original and re-import
    assert prof_mgr.delete_profile(prof.profile_id)
    restored = prof_mgr.import_profile(export_file)
    assert restored.name == prof.name
    assert "copper_rock" in restored.templates
    assert Path(restored.templates["copper_rock"].image_path).exists()


def test_screen_recognition_and_safety_policies(sim_stack) -> None:
    sim = sim_stack["sim"]
    wm = sim_stack["window_manager"]
    rec = sim_stack["recognition"]
    prof = sim_stack["profile"]

    win = wm.get_active_window()
    assert win is not None
    frame = rec.capture_window(win)
    assert frame is not None

    # Resource recognition
    match = rec.match_by_name(frame, prof, "copper_rock")
    assert match is not None
    assert match.confidence >= 0.90

    # Health detection
    sim.health_percent = 60.0
    hp = rec.detect_health_percent(rec.capture_window(win), prof)
    assert hp is not None and 50.0 <= hp <= 70.0

    # Unexpected interface detection
    sim.unexpected_interface_open = True
    unexp = rec.detect_unexpected_interface(rec.capture_window(win), prof)
    assert unexp is not None
    sim.unexpected_interface_open = False

    # Death detection
    sim.is_dead = True
    death = rec.detect_death(rec.capture_window(win), prof)
    assert death is not None
    sim.is_dead = False

    # Safety: refuse CAPTCHA template matching
    bad_entry = TemplateEntry(name="sleepword_captcha", category="ui", image_path="none.png")
    with pytest.raises(ValueError, match="CAPTCHA"):
        rec.load_template(bad_entry)


def test_input_controller_enforces_window_bounds_and_test_mode(sim_stack) -> None:
    wm = sim_stack["window_manager"]
    inp = sim_stack["input"]
    sim = sim_stack["sim"]
    win = wm.get_active_window()
    assert win is not None

    # Out-of-bounds click is blocked
    res_oob = inp.click_window_point(win, 5000, 5000, label="outside")
    assert not res_oob.executed
    assert "outside game window" in res_oob.reason.lower()

    # Test mode previews without mutating simulator clicks
    inp.set_test_mode(True)
    before = len(sim.click_history)
    res_test = inp.click_window_point(win, 110, 130, label="copper_rock")
    assert res_test.executed and res_test.test_mode
    assert len(sim.click_history) == before


def test_hotkey_manager_and_temp_cleanup(app_paths) -> None:
    hk = HotkeyManager()
    fired = []
    hk.bind("emergency_stop", lambda: fired.append("estop"))
    assert hk.trigger_key("F9") == "emergency_stop"
    assert fired == ["estop"]

    # Reject duplicate hotkeys
    errs = hk.update_config(HotkeyConfig(start="F6", pause_resume="F6", stop="F8", emergency_stop="F9"))
    assert errs

    # Temp file cleanup
    stale = app_paths.temp_dir / "stale.tmp"
    stale.write_text("temp", encoding="utf-8")
    assert cleanup_temp_files(app_paths, max_age_hours=0) >= 1
    assert not stale.exists()
