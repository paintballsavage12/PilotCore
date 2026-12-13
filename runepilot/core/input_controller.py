"""Safe OS-level input controller with strict game-window boundary enforcement.

Supports three modes:
1. Test Mode (recognition-only): logs intended actions without sending any OS input.
2. Simulated Mode: routes clicks/keys directly into SimulatedRSCEnvironment.
3. Live Windows Mode: uses standard Win32 SendInput / SetCursorPos APIs only within
   the verified bounding rectangle of the selected game window.
"""

from __future__ import annotations

import random
import sys
import time
from dataclasses import dataclass

from runepilot.core.activity_logger import ActivityLogger
from runepilot.core.models import WindowInfo
from runepilot.simulator.environment import SimulatedRSCEnvironment


@dataclass(frozen=True)
class InputActionResult:
    executed: bool
    test_mode: bool
    screen_x: int
    screen_y: int
    reason: str


class InputController:
    """Executes bounded mouse and keyboard actions using standard OS methods."""

    def __init__(
        self,
        logger: ActivityLogger,
        simulator: SimulatedRSCEnvironment | None = None,
        test_mode: bool = True,
    ) -> None:
        self._logger = logger
        self._simulator = simulator
        self._use_simulator = False
        self._test_mode = test_mode

    @property
    def test_mode(self) -> bool:
        return self._test_mode

    def set_test_mode(self, enabled: bool) -> None:
        self._test_mode = enabled

    def set_simulator(self, simulator: SimulatedRSCEnvironment | None, enabled: bool) -> None:
        self._simulator = simulator
        self._use_simulator = enabled

    def click_window_point(
        self,
        window: WindowInfo | None,
        rel_x: int,
        rel_y: int,
        button: str = "left",
        label: str = "target",
    ) -> InputActionResult:
        """Click a window-relative point after verifying it lies strictly inside the window."""
        if window is None or not window.is_visible or not window.bounds.is_valid():
            return InputActionResult(False, self._test_mode, 0, 0, "Game window unavailable")

        screen_x = window.bounds.x + int(rel_x)
        screen_y = window.bounds.y + int(rel_y)

        # Strict boundary safety check: never send mouse input outside the selected game window
        if not window.bounds.contains(screen_x, screen_y):
            self._logger.warning(
                "Safety",
                f"Blocked mouse action outside game window bounds: ({screen_x}, {screen_y}) for {label}",
            )
            return InputActionResult(
                False,
                self._test_mode,
                screen_x,
                screen_y,
                "Blocked: target coordinate outside game window bounds",
            )

        if self._test_mode:
            self._logger.info(
                "TestMode",
                f"[Preview Only] Would {button}-click {label} at window ({rel_x}, {rel_y})",
            )
            return InputActionResult(
                True, True, screen_x, screen_y, f"Test mode preview: {label}"
            )

        if self._use_simulator and self._simulator is not None:
            outcome = self._simulator.handle_click(rel_x, rel_y, button=button)
            self._logger.info("Simulator", f"Click {label} ({rel_x}, {rel_y}): {outcome}")
            return InputActionResult(True, False, screen_x, screen_y, outcome)

        if sys.platform == "win32":
            self._win32_click(screen_x, screen_y, button=button)
            return InputActionResult(
                True, False, screen_x, screen_y, f"Sent Win32 {button} click to {label}"
            )

        self._logger.warning(
            "Input",
            f"Live OS input is only active on Windows; skipped click on {label} ({rel_x}, {rel_y})",
        )
        return InputActionResult(
            False, False, screen_x, screen_y, "Live OS input requires Windows"
        )

    def press_key(self, window: WindowInfo | None, key: str) -> bool:
        """Send a key press when the game window is available."""
        if window is None or not window.is_visible:
            return False
        if self._test_mode:
            self._logger.info("TestMode", f"[Preview Only] Would press key '{key}'")
            return True
        if self._use_simulator and self._simulator is not None:
            self._simulator.handle_key(key)
            return True
        if sys.platform == "win32":
            self._win32_key_press(key)
            return True
        return False

    @staticmethod
    def compute_delay_seconds(interval_ms: int, jitter_ms: int = 200) -> float:
        base = max(200, interval_ms)
        jitter = random.randint(-abs(jitter_ms), abs(jitter_ms)) if jitter_ms > 0 else 0
        return max(0.15, (base + jitter) / 1000.0)

    @staticmethod
    def _win32_click(x: int, y: int, button: str = "left") -> None:
        import ctypes

        user32 = ctypes.windll.user32
        user32.SetCursorPos(int(x), int(y))
        time.sleep(0.03)
        if button == "right":
            down_flag, up_flag = 0x0008, 0x0010
        else:
            down_flag, up_flag = 0x0002, 0x0004
        user32.mouse_event(down_flag, 0, 0, 0, 0)
        time.sleep(0.03)
        user32.mouse_event(up_flag, 0, 0, 0, 0)

    @staticmethod
    def _win32_key_press(key: str) -> None:
        import ctypes

        vk_map = {
            "escape": 0x1B,
            "enter": 0x0D,
            "space": 0x20,
            "tab": 0x09,
        }
        vk = vk_map.get(key.lower(), ord(key.upper()[0]) if key else 0x20)
        user32 = ctypes.windll.user32
        user32.keybd_event(vk, 0, 0, 0)
        time.sleep(0.03)
        user32.keybd_event(vk, 0, 0x0002, 0)
