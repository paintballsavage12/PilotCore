"""Persistent configuration and training profile management with atomic writes."""

from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path
from typing import Any

from runepilot.core.models import AppSettings, QueueItem, TrainingConfig
from runepilot.paths import AppPaths


def _atomic_write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=".tmp_", suffix=".json", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(payload, fh, indent=2)
        os.replace(tmp_name, path)
    except Exception:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise


class ConfigManager:
    """Manages application settings, reusable training profiles, and persisted queues."""

    def __init__(self, paths: AppPaths) -> None:
        self._paths = paths
        self._queue_file = paths.roaming_dir / "training_queue.json"

    def load_settings(self) -> AppSettings:
        if not self._paths.settings_file.exists():
            settings = AppSettings()
            self.save_settings(settings)
            return settings
        try:
            data = json.loads(self._paths.settings_file.read_text(encoding="utf-8"))
            return AppSettings.from_dict(data)
        except (OSError, json.JSONDecodeError):
            return AppSettings()

    def save_settings(self, settings: AppSettings) -> None:
        _atomic_write_json(self._paths.settings_file, settings.to_dict())

    def list_training_profiles(self, skill_id: str | None = None) -> list[TrainingConfig]:
        profiles: list[TrainingConfig] = []
        if not self._paths.training_profiles_dir.exists():
            return profiles
        for file_path in sorted(self._paths.training_profiles_dir.glob("*.json")):
            try:
                data = json.loads(file_path.read_text(encoding="utf-8"))
                cfg = TrainingConfig.from_dict(data)
                if skill_id is None or cfg.skill_id == skill_id:
                    profiles.append(cfg)
            except (OSError, json.JSONDecodeError, KeyError, ValueError):
                continue
        return profiles

    def save_training_profile(self, config: TrainingConfig) -> Path:
        errors = config.validate()
        if errors:
            raise ValueError("; ".join(errors))
        target = self._paths.training_profiles_dir / f"{config.config_id}.json"
        _atomic_write_json(target, config.to_dict())
        return target

    def load_training_profile(self, config_id: str) -> TrainingConfig | None:
        target = self._paths.training_profiles_dir / f"{config_id}.json"
        if not target.exists():
            return None
        try:
            data = json.loads(target.read_text(encoding="utf-8"))
            return TrainingConfig.from_dict(data)
        except (OSError, json.JSONDecodeError):
            return None

    def delete_training_profile(self, config_id: str) -> bool:
        target = self._paths.training_profiles_dir / f"{config_id}.json"
        if target.exists():
            target.unlink()
            return True
        return False

    def load_queue(self) -> list[QueueItem]:
        if not self._queue_file.exists():
            return []
        try:
            raw = json.loads(self._queue_file.read_text(encoding="utf-8"))
            return [QueueItem.from_dict(item) for item in raw]
        except (OSError, json.JSONDecodeError):
            return []

    def save_queue(self, items: list[QueueItem]) -> None:
        _atomic_write_json(self._queue_file, [item.to_dict() for item in items])
