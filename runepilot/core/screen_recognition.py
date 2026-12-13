"""OpenCV screen capture and template/color recognition engine.

Uses normal OS screen capture (mss) or the simulated framebuffer and OpenCV
template matching. Never reads game memory, injects code, or automates CAPTCHAs.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import cv2
import mss
import numpy as np

from runepilot.core.models import Rect, ServerProfile, TemplateEntry, WindowInfo
from runepilot.simulator.environment import SimulatedRSCEnvironment


@dataclass(frozen=True)
class RecognitionMatch:
    """Single template match result in window-relative coordinates."""

    template_name: str
    rect: Rect
    confidence: float

    @property
    def center(self) -> tuple[int, int]:
        return self.rect.center


class ScreenRecognition:
    """Screen capture and OpenCV visual recognition subsystem."""

    FORBIDDEN_CAPTCHA_TERMS = ("captcha", "sleepword", "fatigue_word", "mod_challenge")

    def __init__(self, simulator: SimulatedRSCEnvironment | None = None) -> None:
        self._simulator = simulator
        self._use_simulator = False
        self._template_cache: dict[str, np.ndarray] = {}

    def set_simulator(self, simulator: SimulatedRSCEnvironment | None, enabled: bool) -> None:
        self._simulator = simulator
        self._use_simulator = enabled

    def clear_cache(self) -> None:
        self._template_cache.clear()

    def capture_window(self, window: WindowInfo) -> np.ndarray | None:
        """Capture the target game window as a BGR NumPy array."""
        if self._use_simulator and self._simulator is not None:
            if not self._simulator.window_available:
                return None
            return self._simulator.render_frame()

        if not window.bounds.is_valid():
            return None

        monitor = {
            "left": window.bounds.x,
            "top": window.bounds.y,
            "width": window.bounds.width,
            "height": window.bounds.height,
        }
        try:
            with mss.mss() as sct:
                shot = sct.grab(monitor)
                img = np.array(shot, dtype=np.uint8)
                return cv2.cvtColor(img, cv2.COLOR_BGRA2BGR)
        except Exception:
            return None

    def load_template(self, entry: TemplateEntry) -> np.ndarray | None:
        # Safety: refuse any CAPTCHA or moderation challenge template
        lower_name = entry.name.lower()
        if any(term in lower_name for term in self.FORBIDDEN_CAPTCHA_TERMS):
            raise ValueError(
                "Safety policy prohibits automating CAPTCHA or moderation challenges."
            )

        path = Path(entry.image_path)
        if not path.exists():
            return None
        key = str(path.resolve())
        if key not in self._template_cache:
            img = cv2.imread(key, cv2.IMREAD_COLOR)
            if img is None:
                return None
            self._template_cache[key] = img
        return self._template_cache[key]

    def match_template(
        self,
        frame: np.ndarray,
        entry: TemplateEntry,
        search_region: Rect | None = None,
        min_confidence: float | None = None,
    ) -> RecognitionMatch | None:
        """Find the best match of a calibrated template within the frame or sub-region."""
        tpl = self.load_template(entry)
        if tpl is None or frame is None or frame.size == 0:
            return None

        offset_x, offset_y = 0, 0
        roi = frame
        if search_region is not None and search_region.is_valid():
            fh, fw = frame.shape[:2]
            x1 = max(0, min(fw, search_region.x))
            y1 = max(0, min(fh, search_region.y))
            x2 = max(x1, min(fw, search_region.right))
            y2 = max(y1, min(fh, search_region.bottom))
            roi = frame[y1:y2, x1:x2]
            offset_x, offset_y = x1, y1

        th, tw = tpl.shape[:2]
        rh, rw = roi.shape[:2]
        if rh < th or rw < tw:
            return None

        res = cv2.matchTemplate(roi, tpl, cv2.TM_CCOEFF_NORMED)
        _min_val, max_val, _min_loc, max_loc = cv2.minMaxLoc(res)
        threshold = min_confidence if min_confidence is not None else entry.confidence_threshold

        if float(max_val) < threshold:
            return None

        return RecognitionMatch(
            template_name=entry.name,
            rect=Rect(offset_x + int(max_loc[0]), offset_y + int(max_loc[1]), int(tw), int(th)),
            confidence=float(max_val),
        )

    def match_by_name(
        self,
        frame: np.ndarray,
        profile: ServerProfile,
        template_name: str,
        search_region: Rect | None = None,
    ) -> RecognitionMatch | None:
        entry = profile.templates.get(template_name)
        if entry is None:
            return None
        threshold = max(entry.confidence_threshold, profile.min_confidence)
        return self.match_template(
            frame, entry, search_region=search_region, min_confidence=threshold
        )

    def detect_health_percent(
        self, frame: np.ndarray, profile: ServerProfile
    ) -> float | None:
        """Estimate health percentage from calibrated health bar region using BGR color matching."""
        region = profile.health_region
        if region is None or not region.is_valid() or frame is None:
            return None
        fh, fw = frame.shape[:2]
        x1 = max(0, min(fw, region.x))
        y1 = max(0, min(fh, region.y))
        x2 = max(x1, min(fw, region.right))
        y2 = max(y1, min(fh, region.bottom))
        if x2 <= x1 or y2 <= y1:
            return None

        roi = frame[y1:y2, x1:x2]
        target = np.array(profile.health_bar_color_bgr, dtype=np.int16)
        diff = np.abs(roi.astype(np.int16) - target)
        mask = np.all(diff <= 55, axis=2)

        # Measure horizontal fill ratio across columns with matching health pixels
        col_has_health = np.any(mask, axis=0)
        ratio = float(np.sum(col_has_health)) / float(max(1, roi.shape[1]))
        return round(max(0.0, min(100.0, ratio * 100.0)), 1)

    def detect_unexpected_interface(
        self, frame: np.ndarray, profile: ServerProfile
    ) -> RecognitionMatch | None:
        """Detect any calibrated unexpected interface or moderation/random-event overlay."""
        if self._use_simulator and self._simulator is not None:
            if self._simulator.captcha_modal_open:
                return RecognitionMatch(
                    template_name="moderation_challenge",
                    rect=Rect(120, 120, 300, 140),
                    confidence=1.0,
                )

        for entry in profile.templates.values():
            if entry.category == "ui_unexpected":
                match = self.match_template(frame, entry)
                if match is not None:
                    return match
        return None

    def detect_death(self, frame: np.ndarray, profile: ServerProfile) -> RecognitionMatch | None:
        """Detect calibrated character death overlay if present."""
        for entry in profile.templates.values():
            if entry.category == "death":
                match = self.match_template(frame, entry)
                if match is not None:
                    return match
        return None

    def test_profile_recognition(
        self, frame: np.ndarray, profile: ServerProfile
    ) -> list[dict[str, object]]:
        """Run a non-destructive recognition benchmark across all templates in a profile."""
        results: list[dict[str, object]] = []
        for name, entry in profile.templates.items():
            tpl = self.load_template(entry)
            if tpl is None:
                results.append(
                    {
                        "name": name,
                        "category": entry.category,
                        "matched": False,
                        "confidence": 0.0,
                        "status": "Image Missing",
                    }
                )
                continue
            th, tw = tpl.shape[:2]
            fh, fw = frame.shape[:2]
            if fh < th or fw < tw:
                results.append(
                    {
                        "name": name,
                        "category": entry.category,
                        "matched": False,
                        "confidence": 0.0,
                        "status": "Frame Smaller Than Template",
                    }
                )
                continue
            res = cv2.matchTemplate(frame, tpl, cv2.TM_CCOEFF_NORMED)
            _min_v, max_v, _min_l, _max_l = cv2.minMaxLoc(res)
            conf = round(float(max_v), 3)
            matched = conf >= max(entry.confidence_threshold, profile.min_confidence)
            results.append(
                {
                    "name": name,
                    "category": entry.category,
                    "matched": matched,
                    "confidence": conf,
                    "status": "Matched" if matched else "Below Threshold",
                }
            )
        return results

    @staticmethod
    def save_region_template(frame: np.ndarray, region: Rect, destination: Path) -> Path:
        """Crop a region from a captured frame and write it as a PNG template."""
        fh, fw = frame.shape[:2]
        x1 = max(0, min(fw, region.x))
        y1 = max(0, min(fh, region.y))
        x2 = max(x1 + 1, min(fw, region.right))
        y2 = max(y1 + 1, min(fh, region.bottom))
        crop = frame[y1:y2, x1:x2]
        destination.parent.mkdir(parents=True, exist_ok=True)
        cv2.imwrite(str(destination), crop)
        return destination
