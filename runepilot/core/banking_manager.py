"""Automatic banking manager for depositing resources and restocking supplies."""

from __future__ import annotations

import numpy as np

from runepilot.core.activity_logger import ActivityLogger
from runepilot.core.input_controller import InputController
from runepilot.core.models import ServerProfile, WindowInfo
from runepilot.core.screen_recognition import ScreenRecognition


class BankingManager:
    """Detects bank interfaces and executes calibrated deposit/close sequences."""

    def __init__(
        self,
        recognition: ScreenRecognition,
        input_controller: InputController,
        logger: ActivityLogger,
    ) -> None:
        self._recognition = recognition
        self._input = input_controller
        self._logger = logger

    def is_bank_open(self, frame: np.ndarray, profile: ServerProfile) -> bool:
        if "bank_header" in profile.templates:
            match = self._recognition.match_by_name(
                frame, profile, "bank_header", search_region=profile.bank_region
            )
            return match is not None
        return False

    def open_bank(self, window: WindowInfo, profile: ServerProfile) -> bool:
        pt = profile.interaction_points.get("bank_booth")
        if pt is None:
            self._logger.warning("Banking", "Bank booth interaction point is not calibrated.")
            return False
        res = self._input.click_window_point(window, pt.x, pt.y, button="left", label="bank_booth")
        return res.executed

    def deposit_all(self, window: WindowInfo, profile: ServerProfile) -> bool:
        pt = profile.interaction_points.get("bank_deposit_all")
        if pt is None:
            self._logger.warning("Banking", "Bank Deposit-All point is not calibrated.")
            return False
        res = self._input.click_window_point(
            window, pt.x, pt.y, button="left", label="bank_deposit_all"
        )
        return res.executed

    def close_bank(self, window: WindowInfo, profile: ServerProfile) -> bool:
        pt = profile.interaction_points.get("bank_close")
        if pt is None:
            return self._input.press_key(window, "escape")
        res = self._input.click_window_point(window, pt.x, pt.y, button="left", label="bank_close")
        return res.executed

    def perform_bank_cycle(
        self, frame: np.ndarray, window: WindowInfo, profile: ServerProfile
    ) -> tuple[bool, str]:
        """Execute one step of a bank cycle: open -> deposit -> close."""
        if not self.is_bank_open(frame, profile):
            if self.open_bank(window, profile):
                return True, "Opening bank interface"
            return False, "Bank booth not calibrated"

        if self.deposit_all(window, profile):
            self.close_bank(window, profile)
            return True, "Deposited inventory and closed bank"
        return False, "Deposit-All point not calibrated"
