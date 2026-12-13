"""Customizable hotkey management (F6 Start, F7 Pause/Resume, F8 Stop, F9 Emergency Stop)."""

from __future__ import annotations

from typing import Callable

from runepilot.core.models import HotkeyConfig

VALID_HOTKEYS = [
    "F1", "F2", "F3", "F4", "F5", "F6", "F7", "F8", "F9", "F10", "F11", "F12",
    "Ctrl+Shift+S", "Ctrl+Shift+P", "Ctrl+Shift+X", "Ctrl+Shift+E",
]


class HotkeyManager:
    """Validates and dispatches customizable Start/Pause/Stop/Emergency Stop hotkeys."""

    def __init__(self, config: HotkeyConfig | None = None) -> None:
        self._config = config or HotkeyConfig()
        self._callbacks: dict[str, Callable[[], None]] = {}

    @property
    def config(self) -> HotkeyConfig:
        return self._config

    def bind(self, action: str, callback: Callable[[], None]) -> None:
        self._callbacks[action] = callback

    def update_config(self, config: HotkeyConfig) -> list[str]:
        """Validate no duplicate bindings and update the active hotkey map."""
        values = [config.start, config.pause_resume, config.stop, config.emergency_stop]
        if any(not v.strip() for v in values):
            return ["All four hotkey actions must have a key assigned."]
        if len(set(v.upper() for v in values)) != len(values):
            return ["Hotkeys must be unique across Start, Pause/Resume, Stop, and Emergency Stop."]
        self._config = config
        return []

    def trigger_key(self, key_sequence: str) -> str | None:
        """Dispatch an action matching key_sequence; returns action name if handled."""
        norm = key_sequence.strip().upper()
        mapping = {
            self._config.start.upper(): "start",
            self._config.pause_resume.upper(): "pause_resume",
            self._config.stop.upper(): "stop",
            self._config.emergency_stop.upper(): "emergency_stop",
        }
        action = mapping.get(norm)
        if action and action in self._callbacks:
            self._callbacks[action]()
            return action
        return None
