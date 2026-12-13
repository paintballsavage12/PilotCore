"""Cross-platform application data and installation path management.

On Windows, user data is stored under %APPDATA%\\RunePilot (roaming settings/profiles)
and %LOCALAPPDATA%\\RunePilot (logs, cache, update downloads, temp files), keeping
installation files completely separate from user data so updates and reinstalls
preserve all user settings, server profiles, calibration data, and training profiles.
"""

from __future__ import annotations

import os
import shutil
import sys
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class AppPaths:
    """Resolved directory layout for RunePilot."""

    install_dir: Path
    roaming_dir: Path
    local_dir: Path
    settings_file: Path
    server_profiles_dir: Path
    training_profiles_dir: Path
    calibration_images_dir: Path
    logs_dir: Path
    updates_dir: Path
    backups_dir: Path
    temp_dir: Path

    def ensure_directories(self) -> None:
        """Create all user-data directories if they do not exist."""
        for directory in (
            self.roaming_dir,
            self.local_dir,
            self.server_profiles_dir,
            self.training_profiles_dir,
            self.calibration_images_dir,
            self.logs_dir,
            self.updates_dir,
            self.backups_dir,
            self.temp_dir,
        ):
            directory.mkdir(parents=True, exist_ok=True)


def get_install_dir() -> Path:
    """Return the installation root (handles PyInstaller frozen builds cleanly)."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


def get_resource_path(relative_path: str) -> Path:
    """Resolve bundled asset paths in both source and PyInstaller frozen modes."""
    base = Path(getattr(sys, "_MEIPASS", get_install_dir()))
    candidate = base / relative_path
    if candidate.exists():
        return candidate
    return get_install_dir() / relative_path


def resolve_app_paths(override_root: Path | None = None) -> AppPaths:
    """Resolve Windows AppData (or POSIX XDG / test override) directories."""
    install_dir = get_install_dir()

    if override_root is not None:
        roaming = override_root / "roaming"
        local = override_root / "local"
    elif sys.platform == "win32":
        appdata = Path(os.environ.get("APPDATA", Path.home() / "AppData" / "Roaming"))
        local_appdata = Path(
            os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local")
        )
        roaming = appdata / "RunePilot"
        local = local_appdata / "RunePilot"
    else:
        xdg_config = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))
        xdg_data = Path(
            os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share")
        )
        roaming = xdg_config / "RunePilot"
        local = xdg_data / "RunePilot"

    paths = AppPaths(
        install_dir=install_dir,
        roaming_dir=roaming,
        local_dir=local,
        settings_file=roaming / "settings.json",
        server_profiles_dir=roaming / "server_profiles",
        training_profiles_dir=roaming / "training_profiles",
        calibration_images_dir=roaming / "calibration_images",
        logs_dir=local / "logs",
        updates_dir=local / "updates",
        backups_dir=local / "backups",
        temp_dir=local / "temp",
    )
    paths.ensure_directories()
    return paths


def cleanup_temp_files(paths: AppPaths, max_age_hours: float = 24.0) -> int:
    """Remove stale temporary files and orphaned update staging folders.

    Returns the number of files/directories removed.
    """
    removed = 0
    cutoff = time.time() - (max_age_hours * 3600.0)

    if not paths.temp_dir.exists():
        return 0

    for entry in paths.temp_dir.iterdir():
        try:
            mtime = entry.stat().st_mtime
            if max_age_hours <= 0 or mtime < cutoff:
                if entry.is_dir():
                    shutil.rmtree(entry, ignore_errors=True)
                else:
                    entry.unlink(missing_ok=True)
                removed += 1
        except OSError:
            continue
    return removed


def create_temp_subdir(paths: AppPaths, prefix: str = "rp_") -> Path:
    """Create a managed temporary subdirectory inside RunePilot's temp folder."""
    paths.temp_dir.mkdir(parents=True, exist_ok=True)
    return Path(tempfile.mkdtemp(prefix=prefix, dir=str(paths.temp_dir)))
