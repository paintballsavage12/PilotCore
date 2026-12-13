"""Base class and contracts for all 18 RuneScape Classic skill modules."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any

import numpy as np

from runepilot.core.banking_manager import BankingManager
from runepilot.core.combat_manager import CombatManager
from runepilot.core.input_controller import InputController
from runepilot.core.inventory_manager import InventoryManager
from runepilot.core.models import (
    ServerProfile,
    SkillCategory,
    TrainingConfig,
    WindowInfo,
)
from runepilot.core.screen_recognition import ScreenRecognition


@dataclass(frozen=True)
class SkillMethod:
    """Configurable training method for a skill."""

    method_id: str
    label: str
    min_level: int
    resource_template: str
    default_resource: str
    default_equipment: list[str] = field(default_factory=list)
    default_supplies: dict[str, int] = field(default_factory=dict)
    calibration_notes: str = ""


@dataclass
class StepResult:
    """Outcome of a single automation tick executed by a skill module."""

    action_description: str
    success: bool = True
    should_stop: bool = False
    stop_reason: str | None = None
    confidence: float | None = None
    supplies_remaining: int | None = None
    completed_cycle: bool = False


@dataclass
class ExecutionContext:
    """Shared engine services passed into each skill step."""

    frame: np.ndarray
    window: WindowInfo
    profile: ServerProfile
    config: TrainingConfig
    recognition: ScreenRecognition
    input_controller: InputController
    inventory: InventoryManager
    banking: BankingManager
    combat: CombatManager


class BaseSkillModule(ABC):
    """Independent, modular contract implemented by every RSC skill."""

    skill_id: str = ""
    display_name: str = ""
    category: SkillCategory = SkillCategory.OTHER
    description: str = ""
    calibration_requirements: list[str] = []
    live_server_status: str = "Configurable routine — requires live server calibration & testing"

    @abstractmethod
    def available_methods(self) -> list[SkillMethod]:
        """Return all configurable training methods for this skill."""

    def default_config(self) -> TrainingConfig:
        methods = self.available_methods()
        first = methods[0] if methods else None
        return TrainingConfig(
            profile_name=f"{self.display_name} Default",
            skill_id=self.skill_id,
            current_level=first.min_level if first else 1,
            target_level=min(99, (first.min_level if first else 1) + 15),
            training_method=first.method_id if first else "",
            training_location="Calibrated Training Spot",
            resource_type=first.default_resource if first else "",
            bank_location="Nearest Bank",
            required_equipment=list(first.default_equipment) if first else [],
            required_supplies=dict(first.default_supplies) if first else {},
        )

    def get_method(self, method_id: str) -> SkillMethod | None:
        for m in self.available_methods():
            if m.method_id == method_id:
                return m
        methods = self.available_methods()
        return methods[0] if methods else None

    def missing_calibrations(
        self, profile: ServerProfile, config: TrainingConfig
    ) -> list[str]:
        """Identify server-specific calibration items missing before live execution."""
        missing = list(profile.missing_core_calibrations())
        method = self.get_method(config.training_method)
        if method and method.resource_template:
            if method.resource_template not in profile.templates:
                missing.append(f"Template image: '{method.resource_template}'")
        if config.enable_banking and "bank_booth" not in profile.interaction_points:
            missing.append("Interaction point: 'bank_booth'")
        return missing

    @abstractmethod
    def execute_step(self, ctx: ExecutionContext) -> StepResult:
        """Execute a single non-blocking step of this skill's training loop."""
