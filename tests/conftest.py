"""Shared pytest fixtures for RunePilot automated tests."""

from __future__ import annotations

from pathlib import Path

import pytest

from runepilot.core.activity_logger import ActivityLogger
from runepilot.core.banking_manager import BankingManager
from runepilot.core.combat_manager import CombatManager
from runepilot.core.config_manager import ConfigManager
from runepilot.core.input_controller import InputController
from runepilot.core.inventory_manager import InventoryManager
from runepilot.core.screen_recognition import ScreenRecognition
from runepilot.core.server_profiles import ServerProfileManager
from runepilot.core.training_queue import TrainingQueueManager
from runepilot.core.window_manager import WindowManager
from runepilot.paths import AppPaths, resolve_app_paths
from runepilot.simulator import SimulatedRSCEnvironment
from runepilot.skills import SkillRegistry


@pytest.fixture
def app_paths(tmp_path: Path) -> AppPaths:
    return resolve_app_paths(override_root=tmp_path)


@pytest.fixture
def activity_logger(app_paths: AppPaths) -> ActivityLogger:
    logger = ActivityLogger(app_paths.logs_dir)
    yield logger
    logger.close()


@pytest.fixture
def sim_stack(app_paths: AppPaths, activity_logger: ActivityLogger):
    sim = SimulatedRSCEnvironment()
    profile = sim.build_calibrated_profile(app_paths.calibration_images_dir)

    wm = WindowManager(sim)
    wm.set_simulator(sim, True)

    rec = ScreenRecognition(sim)
    rec.set_simulator(sim, True)

    inp = InputController(activity_logger, sim, test_mode=False)
    inp.set_simulator(sim, True)

    inv = InventoryManager(rec, inp)
    bank = BankingManager(rec, inp, activity_logger)
    combat = CombatManager(rec, inv, inp, activity_logger)
    cfg_mgr = ConfigManager(app_paths)
    prof_mgr = ServerProfileManager(app_paths)
    prof_mgr.save_profile(profile)
    queue_mgr = TrainingQueueManager(cfg_mgr)
    registry = SkillRegistry()

    return {
        "paths": app_paths,
        "logger": activity_logger,
        "sim": sim,
        "profile": profile,
        "window_manager": wm,
        "recognition": rec,
        "input": inp,
        "inventory": inv,
        "banking": bank,
        "combat": combat,
        "config_manager": cfg_mgr,
        "profile_manager": prof_mgr,
        "queue_manager": queue_mgr,
        "registry": registry,
    }
