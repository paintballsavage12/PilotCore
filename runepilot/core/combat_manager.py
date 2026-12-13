"""Combat manager: health monitoring, food consumption, NPC targeting, and death checks."""

from __future__ import annotations

import numpy as np

from runepilot.core.activity_logger import ActivityLogger
from runepilot.core.input_controller import InputController
from runepilot.core.inventory_manager import InventoryManager
from runepilot.core.models import ServerProfile, TrainingConfig, WindowInfo
from runepilot.core.screen_recognition import RecognitionMatch, ScreenRecognition


class CombatManager:
    """Monitors character health, eats calibrated food, and locates NPC targets."""

    def __init__(
        self,
        recognition: ScreenRecognition,
        inventory: InventoryManager,
        input_controller: InputController,
        logger: ActivityLogger,
    ) -> None:
        self._recognition = recognition
        self._inventory = inventory
        self._input = input_controller
        self._logger = logger

    def read_health_percent(
        self, frame: np.ndarray, profile: ServerProfile
    ) -> float | None:
        return self._recognition.detect_health_percent(frame, profile)

    def check_death(self, frame: np.ndarray, profile: ServerProfile) -> bool:
        return self._recognition.detect_death(frame, profile) is not None

    def ensure_safe_health(
        self,
        frame: np.ndarray,
        window: WindowInfo,
        profile: ServerProfile,
        config: TrainingConfig,
        food_template_name: str = "food_lobster",
    ) -> tuple[bool, str | None]:
        """Eat food if health falls below threshold.

        Returns (is_safe_to_continue, status_message).
        If food is needed but none is found, returns (False, reason) so the engine stops safely.
        """
        hp = self.read_health_percent(frame, profile)
        if hp is None:
            return True, None

        if hp >= config.min_health_percent:
            return True, None

        food_match = self._inventory.find_item_in_inventory(
            frame, profile, food_template_name
        )
        if food_match is None:
            msg = (
                f"Health ({hp:.0f}%) dropped below {config.min_health_percent}% "
                f"and no '{config.food_type}' food was detected in inventory."
            )
            self._logger.warning("Combat", msg)
            return False, msg

        cx, cy = food_match.center
        self._input.click_window_point(
            window, cx, cy, button="left", label=f"eat_{config.food_type}"
        )
        return True, f"Health at {hp:.0f}% — consuming {config.food_type}"

    def find_npc(
        self, frame: np.ndarray, profile: ServerProfile, npc_template: str
    ) -> RecognitionMatch | None:
        return self._recognition.match_by_name(frame, profile, npc_template)
