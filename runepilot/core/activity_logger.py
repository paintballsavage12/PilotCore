"""Structured activity and error logging with rotating log files and subscribers."""

from __future__ import annotations

import logging
import threading
from collections import deque
from dataclasses import dataclass
from datetime import datetime, timezone
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import Callable


@dataclass(frozen=True)
class ActivityEntry:
    timestamp: str
    level: str  # INFO, SUCCESS, WARNING, ERROR
    category: str
    message: str


class ActivityLogger:
    """Thread-safe activity & error logger backed by rotating files and memory buffer."""

    def __init__(self, logs_dir: Path, max_entries: int = 1000) -> None:
        self._logs_dir = logs_dir
        self._logs_dir.mkdir(parents=True, exist_ok=True)
        self._entries: deque[ActivityEntry] = deque(maxlen=max_entries)
        self._listeners: list[Callable[[ActivityEntry], None]] = []
        self._lock = threading.RLock()

        self._logger = logging.getLogger(f"runepilot.{id(self)}")
        self._logger.setLevel(logging.DEBUG)
        self._logger.propagate = False

        log_file = self._logs_dir / "runepilot.log"
        handler = RotatingFileHandler(
            log_file, maxBytes=2 * 1024 * 1024, backupCount=5, encoding="utf-8"
        )
        formatter = logging.Formatter(
            "%(asctime)s [%(levelname)s] %(message)s", datefmt="%Y-%m-%d %H:%M:%S"
        )
        handler.setFormatter(formatter)
        self._logger.addHandler(handler)
        self._handler = handler

    @property
    def log_file_path(self) -> Path:
        return self._logs_dir / "runepilot.log"

    def subscribe(self, callback: Callable[[ActivityEntry], None]) -> None:
        with self._lock:
            if callback not in self._listeners:
                self._listeners.append(callback)

    def unsubscribe(self, callback: Callable[[ActivityEntry], None]) -> None:
        with self._lock:
            if callback in self._listeners:
                self._listeners.remove(callback)

    def log(self, level: str, category: str, message: str) -> ActivityEntry:
        normalized = level.upper()
        entry = ActivityEntry(
            timestamp=datetime.now(timezone.utc).strftime("%H:%M:%S"),
            level=normalized,
            category=category,
            message=message,
        )
        with self._lock:
            self._entries.append(entry)
            listeners = list(self._listeners)

        py_level = {
            "DEBUG": logging.DEBUG,
            "INFO": logging.INFO,
            "SUCCESS": logging.INFO,
            "WARNING": logging.WARNING,
            "ERROR": logging.ERROR,
        }.get(normalized, logging.INFO)
        self._logger.log(py_level, "[%s] %s", category, message)

        for listener in listeners:
            try:
                listener(entry)
            except Exception:
                pass
        return entry

    def info(self, category: str, message: str) -> ActivityEntry:
        return self.log("INFO", category, message)

    def success(self, category: str, message: str) -> ActivityEntry:
        return self.log("SUCCESS", category, message)

    def warning(self, category: str, message: str) -> ActivityEntry:
        return self.log("WARNING", category, message)

    def error(self, category: str, message: str) -> ActivityEntry:
        return self.log("ERROR", category, message)

    def recent(self, limit: int = 100, level: str | None = None) -> list[ActivityEntry]:
        with self._lock:
            items = list(self._entries)
        if level and level.upper() != "ALL":
            target = level.upper()
            items = [e for e in items if e.level == target]
        return items[-limit:]

    def clear(self) -> None:
        with self._lock:
            self._entries.clear()

    def export_text(self, destination: Path) -> Path:
        with self._lock:
            lines = [
                f"{e.timestamp} [{e.level}] [{e.category}] {e.message}"
                for e in self._entries
            ]
        destination.write_text("\n".join(lines) + "\n", encoding="utf-8")
        return destination

    def close(self) -> None:
        self._logger.removeHandler(self._handler)
        self._handler.close()
