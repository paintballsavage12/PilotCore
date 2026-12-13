"""Game client window detection and manual selection (Windows Win32 + simulator fallback)."""

from __future__ import annotations

import sys
from typing import Any

from runepilot.core.models import Rect, WindowInfo
from runepilot.simulator.environment import SimulatedRSCEnvironment


class WindowManager:
    """Enumerates, selects, and tracks target game windows safely."""

    def __init__(self, simulator: SimulatedRSCEnvironment | None = None) -> None:
        self._simulator = simulator
        self._use_simulator = False
        self._selected_handle: int | None = None
        self._title_pattern: str = ""

    def set_simulator(self, simulator: SimulatedRSCEnvironment | None, enabled: bool) -> None:
        self._simulator = simulator
        self._use_simulator = enabled
        if enabled and simulator:
            info = simulator.get_window_info()
            self._selected_handle = info.handle if info else None

    @property
    def is_simulated(self) -> bool:
        return self._use_simulator and self._simulator is not None

    def set_title_pattern(self, pattern: str) -> None:
        self._title_pattern = pattern.strip()

    def select_window(self, handle: int | None) -> None:
        self._selected_handle = handle

    def list_windows(self) -> list[WindowInfo]:
        """List available candidate windows (simulated or live OS windows)."""
        if self.is_simulated and self._simulator is not None:
            info = self._simulator.get_window_info()
            return [info] if info else []

        if sys.platform == "win32":
            return self._list_windows_win32()
        return []

    def get_active_window(self) -> WindowInfo | None:
        """Resolve the currently selected or pattern-matched game window."""
        windows = self.list_windows()
        if not windows:
            return None

        if self._selected_handle is not None:
            for win in windows:
                if win.handle == self._selected_handle and win.is_visible:
                    return win

        if self._title_pattern:
            needle = self._title_pattern.lower()
            for win in windows:
                if needle in win.title.lower() and win.is_visible:
                    self._selected_handle = win.handle
                    return win

        return None

    def is_window_available(self) -> bool:
        win = self.get_active_window()
        return win is not None and win.is_visible and win.bounds.is_valid()

    @staticmethod
    def _list_windows_win32() -> list[WindowInfo]:
        import ctypes
        from ctypes import wintypes

        user32 = ctypes.windll.user32
        results: list[WindowInfo] = []
        fg_hwnd = user32.GetForegroundWindow()

        WNDENUMPROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

        def callback(hwnd: int, _lparam: int) -> bool:
            if not user32.IsWindowVisible(hwnd):
                return True
            length = user32.GetWindowTextLengthW(hwnd)
            if length <= 0:
                return True
            buf = ctypes.create_unicode_buffer(length + 1)
            user32.GetWindowTextW(hwnd, buf, length + 1)
            title = buf.value.strip()
            if not title:
                return True
            rect = wintypes.RECT()
            if not user32.GetWindowRect(hwnd, ctypes.byref(rect)):
                return True
            width = rect.right - rect.left
            height = rect.bottom - rect.top
            if width <= 50 or height <= 50:
                return True
            results.append(
                WindowInfo(
                    handle=int(hwnd),
                    title=title,
                    bounds=Rect(rect.left, rect.top, width, height),
                    is_visible=True,
                    is_foreground=(int(hwnd) == int(fg_hwnd)),
                    is_simulated=False,
                )
            )
            return True

        user32.EnumWindows(WNDENUMPROC(callback), 0)
        return results
