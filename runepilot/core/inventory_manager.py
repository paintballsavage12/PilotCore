"""Classic 30-slot inventory detection, occupancy counting, and item actions."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from runepilot.core.input_controller import InputController
from runepilot.core.models import Rect, ServerProfile, WindowInfo
from runepilot.core.screen_recognition import RecognitionMatch, ScreenRecognition


@dataclass(frozen=True)
class InventorySnapshot:
    used_slots: int
    capacity: int
    occupied_indices: list[int]

    @property
    def is_full(self) -> bool:
        return self.used_slots >= self.capacity

    @property
    def free_slots(self) -> int:
        return max(0, self.capacity - self.used_slots)


class InventoryManager:
    """Monitors RSC 30-slot inventory grid via OpenCV variance/template checks."""

    def __init__(
        self, recognition: ScreenRecognition, input_controller: InputController
    ) -> None:
        self._recognition = recognition
        self._input = input_controller

    def get_slot_rects(self, profile: ServerProfile) -> list[Rect]:
        region = profile.inventory_region
        if region is None or not region.is_valid():
            return []
        rows = max(1, profile.inventory_rows)
        cols = max(1, profile.inventory_cols)
        slot_w = region.width // cols
        slot_h = region.height // rows
        rects: list[Rect] = []
        for r in range(rows):
            for c in range(cols):
                rects.append(
                    Rect(
                        region.x + c * slot_w,
                        region.y + r * slot_h,
                        slot_w,
                        slot_h,
                    )
                )
        return rects

    def scan_inventory(
        self, frame: np.ndarray, profile: ServerProfile
    ) -> InventorySnapshot | None:
        """Estimate occupied slots using interior pixel standard deviation per slot."""
        slot_rects = self.get_slot_rects(profile)
        if not slot_rects or frame is None:
            return None

        fh, fw = frame.shape[:2]
        occupied: list[int] = []
        for idx, sr in enumerate(slot_rects):
            # Sample inner 65% of slot to ignore grid borders
            pad_x = max(2, sr.width // 6)
            pad_y = max(2, sr.height // 6)
            x1 = max(0, min(fw, sr.x + pad_x))
            y1 = max(0, min(fh, sr.y + pad_y))
            x2 = max(x1 + 1, min(fw, sr.right - pad_x))
            y2 = max(y1 + 1, min(fh, sr.bottom - pad_y))
            patch = frame[y1:y2, x1:x2]
            if patch.size == 0:
                continue
            std_dev = float(np.std(patch))
            if std_dev >= 14.0:
                occupied.append(idx)

        return InventorySnapshot(
            used_slots=len(occupied),
            capacity=len(slot_rects),
            occupied_indices=occupied,
        )

    def find_item_in_inventory(
        self, frame: np.ndarray, profile: ServerProfile, template_name: str
    ) -> RecognitionMatch | None:
        if profile.inventory_region is None or not profile.inventory_region.is_valid():
            return None
        return self._recognition.match_by_name(
            frame, profile, template_name, search_region=profile.inventory_region
        )

    def count_item_matches(
        self, frame: np.ndarray, profile: ServerProfile, template_name: str
    ) -> int | None:
        """Count how many inventory slots match a calibrated item template."""
        if template_name not in profile.templates:
            return None
        slot_rects = self.get_slot_rects(profile)
        if not slot_rects:
            return None
        count = 0
        for sr in slot_rects:
            match = self._recognition.match_by_name(
                frame, profile, template_name, search_region=sr
            )
            if match is not None:
                count += 1
        return count

    def drop_slot(
        self, window: WindowInfo, profile: ServerProfile, slot_index: int
    ) -> bool:
        slot_rects = self.get_slot_rects(profile)
        if not (0 <= slot_index < len(slot_rects)):
            return False
        cx, cy = slot_rects[slot_index].center
        res = self._input.click_window_point(
            window, cx, cy, button="right", label=f"inventory_slot_{slot_index + 1}"
        )
        return res.executed
