"""RustPilot executable discovery, GitHub Releases download, and Windows process launcher."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path
from typing import Callable

import requests

from runepilot.paths import AppPaths

RUSTPILOT_GITHUB_REPO = "paintballsavage12/Rust-TC-Studio"
RUSTPILOT_EXE_NAME = "RustPilot.exe"
RUSTPILOT_LATEST_API = f"https://api.github.com/repos/{RUSTPILOT_GITHUB_REPO}/releases/latest"


class RustPilotManager:
    """Manages locating, downloading, launching, and focusing RustPilot.exe from Pilot Core."""

    def __init__(self, paths: AppPaths) -> None:
        self._paths = paths
        self._apps_dir = paths.local_dir / "apps"
        self._apps_dir.mkdir(parents=True, exist_ok=True)
        self._process: subprocess.Popen | None = None

    @property
    def managed_exe_path(self) -> Path:
        return self._apps_dir / RUSTPILOT_EXE_NAME

    def find_executable(self) -> Path | None:
        """Locate RustPilot.exe next to the installed app or in Pilot Core's managed apps dir."""
        candidates: list[Path] = []
        if getattr(sys, "frozen", False):
            candidates.append(Path(sys.executable).resolve().parent / RUSTPILOT_EXE_NAME)
        candidates.append(self.managed_exe_path)
        candidates.append(Path.cwd() / RUSTPILOT_EXE_NAME)
        for path in candidates:
            if path.exists() and path.is_file() and path.stat().st_size > 100_000:
                return path
        return None

    def is_running(self) -> bool:
        if self._process is None:
            return False
        return self._process.poll() is None

    def fetch_latest_release(self, timeout: float = 10.0) -> tuple[str, str]:
        """Return (version_tag, download_url) for the latest RustPilot.exe on GitHub Releases."""
        resp = requests.get(
            RUSTPILOT_LATEST_API,
            headers={"Accept": "application/vnd.github+json", "User-Agent": "PilotCore/1.3"},
            timeout=timeout,
        )
        resp.raise_for_status()
        data = resp.json()
        tag = str(data.get("tag_name", "latest"))
        for asset in data.get("assets") or []:
            name = str(asset.get("name", ""))
            if name.lower() == RUSTPILOT_EXE_NAME.lower():
                return tag, str(asset["browser_download_url"])
        raise RuntimeError(f"No {RUSTPILOT_EXE_NAME} asset found in release {tag}.")

    def download_latest(
        self,
        progress_cb: Callable[[int, int], None] | None = None,
        timeout: float = 60.0,
    ) -> tuple[Path, str]:
        """Download the latest RustPilot.exe into Pilot Core's managed apps folder."""
        tag, url = self.fetch_latest_release()
        self._apps_dir.mkdir(parents=True, exist_ok=True)
        tmp_path = self._apps_dir / f"{RUSTPILOT_EXE_NAME}.download"

        with requests.get(
            url,
            headers={"User-Agent": "PilotCore/1.3"},
            stream=True,
            timeout=timeout,
        ) as resp:
            resp.raise_for_status()
            total = int(resp.headers.get("Content-Length") or 0)
            downloaded = 0
            with tmp_path.open("wb") as fh:
                for chunk in resp.iter_content(chunk_size=65536):
                    if chunk:
                        fh.write(chunk)
                        downloaded += len(chunk)
                        if progress_cb is not None:
                            progress_cb(downloaded, total)

        os.replace(tmp_path, self.managed_exe_path)
        return self.managed_exe_path, tag

    def _find_windows_hwnd(self) -> int | None:
        """Locate the RustPilot window handle on Windows (even if currently hidden)."""
        if sys.platform != "win32":
            return None
        try:
            import ctypes
            from ctypes import wintypes

            user32 = ctypes.windll.user32
            found_hwnd: list[int] = []

            @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
            def _enum_cb(hwnd: int, _lparam: int) -> bool:
                length = user32.GetWindowTextLengthW(hwnd)
                if length <= 0:
                    return True
                buf = ctypes.create_unicode_buffer(length + 1)
                user32.GetWindowTextW(hwnd, buf, length + 1)
                title = buf.value.lower()
                if "rustpilot" in title and "pilot core" not in title and "pilotcore" not in title:
                    found_hwnd.append(hwnd)
                    return False
                return True

            user32.EnumWindows(_enum_cb, 0)
            return found_hwnd[0] if found_hwnd else None
        except Exception:
            return None

    def focus_window(self) -> bool:
        """Show and bring a running RustPilot window to the foreground on Windows."""
        hwnd = self._find_windows_hwnd()
        if hwnd is None:
            return False
        try:
            import ctypes

            user32 = ctypes.windll.user32
            user32.ShowWindow(hwnd, 5)  # SW_SHOW (in case it was hidden)
            user32.ShowWindow(hwnd, 9)  # SW_RESTORE
            user32.SetForegroundWindow(hwnd)
            return True
        except Exception:
            return False

    def hide_window(self) -> bool:
        """Hide the RustPilot window so only one app window/taskbar tab is visible at a time."""
        hwnd = self._find_windows_hwnd()
        if hwnd is None:
            return False
        try:
            import ctypes

            ctypes.windll.user32.ShowWindow(hwnd, 0)  # SW_HIDE
            return True
        except Exception:
            return False

    def get_window_rect(self) -> tuple[int, int, int, int] | None:
        """Return (left, top, right, bottom) of the RustPilot window on Windows if visible."""
        hwnd = self._find_windows_hwnd()
        if hwnd is None:
            return None
        try:
            import ctypes
            from ctypes import wintypes

            user32 = ctypes.windll.user32
            if not user32.IsWindowVisible(hwnd) or user32.IsIconic(hwnd):
                return None
            rect = wintypes.RECT()
            if user32.GetWindowRect(hwnd, ctypes.byref(rect)):
                return (rect.left, rect.top, rect.right, rect.bottom)
        except Exception:
            return None
        return None

    def launch(self, exe_path: Path | None = None) -> tuple[bool, str]:
        """Launch RustPilot.exe or focus it if already running."""
        if self.is_running():
            self.focus_window()
            return True, "Focused running RustPilot window."

        target = exe_path or self.find_executable()
        if target is None or not target.exists():
            return False, "RustPilot.exe is not installed locally yet."

        if sys.platform != "win32":
            return False, "RustPilot.exe is a native Windows executable and can only be launched on Windows."

        creation_flags = getattr(subprocess, "DETACHED_PROCESS", 0) | getattr(
            subprocess, "CREATE_NEW_PROCESS_GROUP", 0
        )
        self._process = subprocess.Popen(
            [str(target)],
            cwd=str(target.parent),
            creationflags=creation_flags,
        )
        return True, f"Launched {target.name}."

    def stop(self) -> None:
        if self._process is not None and self._process.poll() is None:
            try:
                self._process.terminate()
            except Exception:
                pass
        self._process = None
