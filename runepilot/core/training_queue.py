"""Multi-skill training queue with validation, reordering, and manual-prep pause."""

from __future__ import annotations

from runepilot.core.config_manager import ConfigManager
from runepilot.core.models import QueueItem, ServerProfile, TrainingConfig


class TrainingQueueManager:
    """Manages an ordered queue of skill training tasks with persistence."""

    def __init__(self, config_manager: ConfigManager) -> None:
        self._config_manager = config_manager
        self._items: list[QueueItem] = self._config_manager.load_queue()

    @property
    def items(self) -> list[QueueItem]:
        return list(self._items)

    def save(self) -> None:
        self._config_manager.save_queue(self._items)

    def add_task(self, config: TrainingConfig, manual_prep_note: str = "") -> QueueItem:
        errors = config.validate()
        if errors:
            raise ValueError("; ".join(errors))
        item = QueueItem(config=config, status="Pending", manual_prep_note=manual_prep_note)
        self._items.append(item)
        self.save()
        return item

    def remove_task(self, item_id: str) -> bool:
        before = len(self._items)
        self._items = [it for it in self._items if it.item_id != item_id]
        if len(self._items) != before:
            self.save()
            return True
        return False

    def move_task(self, item_id: str, direction: int) -> bool:
        """Move task up (direction=-1) or down (direction=+1)."""
        idx = next((i for i, it in enumerate(self._items) if it.item_id == item_id), None)
        if idx is None:
            return False
        new_idx = idx + direction
        if not (0 <= new_idx < len(self._items)):
            return False
        self._items[idx], self._items[new_idx] = self._items[new_idx], self._items[idx]
        self.save()
        return True

    def set_status(self, item_id: str, status: str) -> None:
        for it in self._items:
            if it.item_id == item_id:
                it.status = status
                self.save()
                return

    def toggle_pause(self, item_id: str) -> str | None:
        for it in self._items:
            if it.item_id == item_id:
                if it.status == "Paused":
                    it.status = "Pending"
                elif it.status in ("Pending", "Active"):
                    it.status = "Paused"
                self.save()
                return it.status
        return None

    def clear_all(self) -> None:
        self._items.clear()
        self.save()

    def next_ready_task(
        self, profile: ServerProfile | None
    ) -> tuple[QueueItem | None, str | None]:
        """Return (next_item, pause_reason).

        If the next pending task requires manual preparation or fails validation,
        returns (item, reason) so the engine pauses instead of running blindly.
        """
        for item in self._items:
            if item.status != "Pending":
                continue
            errors = item.config.validate()
            if errors:
                return item, f"Validation failed: {'; '.join(errors)}"
            if profile is None:
                return item, "No active server profile selected."
            if not profile.automation_permitted_acknowledged:
                return (
                    item,
                    "Server profile has not confirmed that automation is permitted on this server.",
                )
            if item.config.requires_manual_prep:
                note = item.manual_prep_note or "Verify equipment, location, and supplies before continuing."
                return item, f"Manual preparation required: {note}"
            return item, None
        return None, None
