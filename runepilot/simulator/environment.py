"""Simulated RuneScape Classic testing environment for safe offline verification.

Renders realistic OpenCV BGR frames containing recognizable resources (rocks, trees,
fishing spots), NPCs, a 30-slot inventory grid, health bar, bank interface, unexpected
modal dialogs, and death state so recognition, safety stops, and all skill modules can
be tested deterministically without a live game client.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import cv2
import numpy as np

from runepilot.core.models import (
    InteractionPoint,
    Rect,
    ServerProfile,
    TemplateEntry,
    WindowInfo,
)

CANVAS_WIDTH = 800
CANVAS_HEIGHT = 520

INVENTORY_RECT = Rect(560, 200, 220, 264)  # 5 cols x 6 rows (44x44 per slot)
HEALTH_RECT = Rect(560, 24, 200, 22)
BANK_RECT = Rect(70, 55, 450, 310)
SKILL_RECT = Rect(560, 70, 220, 110)
CHAT_RECT = Rect(12, 392, 530, 116)


@dataclass
class SimEntity:
    name: str
    category: str  # resource, npc
    x: int
    y: int
    width: int
    height: int
    color_bgr: tuple[int, int, int]
    accent_bgr: tuple[int, int, int]
    active: bool = True

    @property
    def rect(self) -> Rect:
        return Rect(self.x, self.y, self.width, self.height)


@dataclass
class SimulatedRSCEnvironment:
    """Deterministic OpenCV-rendered RSC game simulator for testing and calibration demos."""

    window_title: str = "RunePilot Simulated RSC Client"
    window_available: bool = True
    health_percent: float = 100.0
    is_dead: bool = False
    bank_open: bool = False
    unexpected_interface_open: bool = False
    captcha_modal_open: bool = False
    current_level: int = 15
    xp_total: int = 2411
    inventory_slots: list[str | None] = field(default_factory=lambda: [None] * 30)
    bank_items: dict[str, int] = field(
        default_factory=lambda: {
            "food_lobster": 25,
            "bronze_bar": 30,
            "raw_fish": 30,
            "logs": 40,
            "runes": 100,
            "arrows": 150,
            "herbs": 20,
            "vials": 20,
        }
    )
    click_history: list[tuple[int, int, str]] = field(default_factory=list)
    key_history: list[str] = field(default_factory=list)
    entities: list[SimEntity] = field(default_factory=list)

    def __post_init__(self) -> None:
        if not self.entities:
            self.entities = [
                SimEntity("copper_rock", "resource", 90, 110, 44, 44, (65, 110, 180), (140, 175, 220)),
                SimEntity("iron_rock", "resource", 170, 120, 44, 44, (55, 72, 120), (110, 130, 170)),
                SimEntity("coal_rock", "resource", 250, 110, 44, 44, (45, 45, 52), (95, 95, 105)),
                SimEntity("oak_tree", "resource", 100, 210, 48, 48, (40, 135, 55), (35, 78, 120)),
                SimEntity("willow_tree", "resource", 190, 215, 48, 48, (60, 165, 95), (50, 100, 130)),
                SimEntity("fishing_spot", "resource", 330, 220, 48, 44, (195, 145, 45), (245, 210, 120)),
                SimEntity("npc_goblin", "npc", 340, 115, 44, 48, (50, 160, 85), (45, 70, 200)),
                SimEntity("npc_guard", "npc", 430, 120, 44, 48, (150, 150, 165), (55, 55, 195)),
                SimEntity("agility_obstacle", "resource", 430, 225, 46, 44, (150, 95, 200), (220, 190, 250)),
                SimEntity("thieving_stall", "resource", 270, 295, 48, 44, (85, 135, 210), (235, 215, 90)),
                SimEntity("anvil_station", "resource", 110, 295, 46, 44, (105, 105, 115), (195, 195, 210)),
                SimEntity("range_station", "resource", 190, 295, 46, 44, (50, 85, 215), (90, 190, 250)),
            ]
        # Start with a few food items in inventory
        self.inventory_slots[0] = "food_lobster"
        self.inventory_slots[1] = "food_lobster"
        self.inventory_slots[2] = "food_lobster"

    def get_window_info(self) -> WindowInfo | None:
        if not self.window_available:
            return None
        return WindowInfo(
            handle=999001,
            title=self.window_title,
            bounds=Rect(0, 0, CANVAS_WIDTH, CANVAS_HEIGHT),
            is_visible=True,
            is_foreground=True,
            is_simulated=True,
        )

    def _draw_entity(self, frame: np.ndarray, ent: SimEntity) -> None:
        if not ent.active:
            return
        x1, y1 = ent.x, ent.y
        x2, y2 = ent.x + ent.width, ent.y + ent.height
        cv2.rectangle(frame, (x1, y1), (x2, y2), ent.color_bgr, -1)
        cv2.rectangle(frame, (x1, y1), (x2, y2), ent.accent_bgr, 2)
        # Distinct geometric marker inside each entity so template matching is unambiguous
        cx, cy = (x1 + x2) // 2, (y1 + y2) // 2
        if ent.category == "npc":
            cv2.circle(frame, (cx, cy - 6), 8, ent.accent_bgr, -1)
            cv2.line(frame, (cx - 10, cy + 10), (cx + 10, cy + 10), (240, 240, 240), 2)
        elif "tree" in ent.name:
            pts = np.array([[cx, y1 + 6], [x1 + 8, y2 - 12], [x2 - 8, y2 - 12]], np.int32)
            cv2.fillPoly(frame, [pts], ent.accent_bgr)
        elif "fishing" in ent.name:
            cv2.ellipse(frame, (cx, cy), (14, 7), 0, 0, 360, ent.accent_bgr, 2)
            cv2.circle(frame, (cx + 6, cy - 2), 3, (255, 255, 255), -1)
        else:
            pts = np.array(
                [[cx, y1 + 6], [x2 - 7, cy], [cx, y2 - 6], [x1 + 7, cy]], np.int32
            )
            cv2.fillPoly(frame, [pts], ent.accent_bgr)

    def _draw_slot_item(self, frame: np.ndarray, slot_rect: Rect, item_name: str) -> None:
        palette = {
            "copper_ore": (65, 110, 190),
            "iron_ore": (80, 95, 140),
            "coal": (55, 55, 65),
            "logs": (45, 95, 145),
            "raw_fish": (210, 165, 75),
            "food_lobster": (55, 85, 225),
            "crafted_item": (185, 110, 230),
            "bones": (225, 225, 230),
        }
        color = palette.get(item_name, (165, 140, 200))
        cx, cy = slot_rect.center
        cv2.circle(frame, (cx, cy), 12, color, -1)
        cv2.circle(frame, (cx, cy), 12, (245, 245, 245), 1)
        cv2.putText(
            frame,
            item_name[:2].upper(),
            (cx - 9, cy + 4),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.35,
            (15, 15, 20),
            1,
        )

    def render_frame(self) -> np.ndarray:
        """Render the current simulated RSC viewport as a BGR OpenCV image."""
        frame = np.full((CANVAS_HEIGHT, CANVAS_WIDTH, 3), (38, 48, 36), dtype=np.uint8)

        # Viewport frame & right sidebar
        cv2.rectangle(frame, (0, 0), (545, 385), (42, 62, 46), -1)
        cv2.rectangle(frame, (550, 0), (CANVAS_WIDTH - 1, CANVAS_HEIGHT - 1), (32, 28, 40), -1)
        cv2.rectangle(frame, (CHAT_RECT.x, CHAT_RECT.y), (CHAT_RECT.right, CHAT_RECT.bottom), (26, 24, 30), -1)

        # Entities in game viewport
        for ent in self.entities:
            self._draw_entity(frame, ent)

        # Health bar
        cv2.rectangle(
            frame,
            (HEALTH_RECT.x, HEALTH_RECT.y),
            (HEALTH_RECT.right, HEALTH_RECT.bottom),
            (35, 35, 145),
            -1,
        )
        fill_w = int(HEALTH_RECT.width * max(0.0, min(100.0, self.health_percent)) / 100.0)
        if fill_w > 0:
            cv2.rectangle(
                frame,
                (HEALTH_RECT.x, HEALTH_RECT.y),
                (HEALTH_RECT.x + fill_w, HEALTH_RECT.bottom),
                (48, 200, 56),
                -1,
            )
        cv2.rectangle(
            frame,
            (HEALTH_RECT.x, HEALTH_RECT.y),
            (HEALTH_RECT.right, HEALTH_RECT.bottom),
            (210, 210, 220),
            1,
        )

        # Skill box
        cv2.rectangle(
            frame,
            (SKILL_RECT.x, SKILL_RECT.y),
            (SKILL_RECT.right, SKILL_RECT.bottom),
            (44, 38, 56),
            -1,
        )
        cv2.putText(
            frame,
            f"LVL {self.current_level} | XP {self.xp_total}",
            (SKILL_RECT.x + 12, SKILL_RECT.y + 42),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.52,
            (240, 240, 250),
            1,
        )

        # 30-slot inventory (5 cols x 6 rows)
        slot_w = INVENTORY_RECT.width // 5
        slot_h = INVENTORY_RECT.height // 6
        for idx in range(30):
            r = idx // 5
            c = idx % 5
            sr = Rect(
                INVENTORY_RECT.x + c * slot_w,
                INVENTORY_RECT.y + r * slot_h,
                slot_w,
                slot_h,
            )
            cv2.rectangle(frame, (sr.x + 1, sr.y + 1), (sr.right - 2, sr.bottom - 2), (48, 42, 60), -1)
            cv2.rectangle(frame, (sr.x + 1, sr.y + 1), (sr.right - 2, sr.bottom - 2), (82, 72, 102), 1)
            item = self.inventory_slots[idx]
            if item:
                self._draw_slot_item(frame, sr, item)

        # Bank overlay
        if self.bank_open:
            cv2.rectangle(
                frame,
                (BANK_RECT.x, BANK_RECT.y),
                (BANK_RECT.right, BANK_RECT.bottom),
                (52, 46, 68),
                -1,
            )
            cv2.rectangle(
                frame,
                (BANK_RECT.x, BANK_RECT.y),
                (BANK_RECT.right, BANK_RECT.bottom),
                (180, 130, 245),
                2,
            )
            cv2.putText(
                frame,
                "BANK OF RUNEPILOT",
                (BANK_RECT.x + 18, BANK_RECT.y + 28),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.65,
                (255, 255, 255),
                2,
            )
            # Deposit all button
            cv2.rectangle(frame, (380, 320), (500, 352), (124, 58, 237), -1)
            cv2.putText(frame, "DEPOSIT ALL", (388, 341), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (255, 255, 255), 1)

        # Unexpected interface overlay
        if self.unexpected_interface_open or self.captcha_modal_open:
            label = "MODERATION CHALLENGE" if self.captcha_modal_open else "UNEXPECTED INTERFACE"
            cv2.rectangle(frame, (120, 120), (420, 260), (40, 40, 200), -1)
            cv2.rectangle(frame, (120, 120), (420, 260), (255, 255, 255), 2)
            cv2.putText(frame, label, (138, 195), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)

        # Death overlay
        if self.is_dead:
            cv2.rectangle(frame, (100, 140), (440, 250), (20, 20, 25), -1)
            cv2.rectangle(frame, (100, 140), (440, 250), (68, 68, 239), 3)
            cv2.putText(frame, "OH DEAR, YOU ARE DEAD", (125, 202), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (68, 68, 239), 2)

        return frame

    def handle_click(self, x: int, y: int, button: str = "left") -> str:
        """Process a simulated mouse click and mutate simulated game state."""
        self.click_history.append((x, y, button))

        if self.bank_open:
            # Deposit all area
            if 380 <= x <= 500 and 320 <= y <= 352:
                self.inventory_slots = [None] * 30
                self.inventory_slots[0] = "food_lobster"
                return "Deposited inventory into bank"
            # Close bank area
            if 485 <= x <= 520 and 55 <= y <= 90:
                self.bank_open = False
                return "Closed bank interface"

        # Click inside inventory (eat food if food_lobster)
        if INVENTORY_RECT.contains(x, y):
            slot_w = INVENTORY_RECT.width // 5
            slot_h = INVENTORY_RECT.height // 6
            col = min(4, max(0, (x - INVENTORY_RECT.x) // slot_w))
            row = min(5, max(0, (y - INVENTORY_RECT.y) // slot_h))
            idx = row * 5 + col
            if self.inventory_slots[idx] == "food_lobster":
                self.inventory_slots[idx] = None
                self.health_percent = min(100.0, self.health_percent + 35.0)
                return f"Consumed food in slot {idx + 1}"
            if button == "right" and self.inventory_slots[idx] is not None:
                dropped = self.inventory_slots[idx]
                self.inventory_slots[idx] = None
                return f"Dropped {dropped} from slot {idx + 1}"

        # Click on entities
        for ent in self.entities:
            if ent.active and ent.rect.contains(x, y):
                item_map = {
                    "copper_rock": ("copper_ore", 18),
                    "iron_rock": ("iron_ore", 35),
                    "coal_rock": ("coal", 50),
                    "oak_tree": ("logs", 38),
                    "willow_tree": ("logs", 68),
                    "fishing_spot": ("raw_fish", 40),
                    "npc_goblin": ("bones", 24),
                    "npc_guard": ("bones", 45),
                    "agility_obstacle": (None, 30),
                    "thieving_stall": ("crafted_item", 36),
                    "anvil_station": ("crafted_item", 50),
                    "range_station": ("food_lobster", 45),
                }
                item_name, xp_gain = item_map.get(ent.name, ("crafted_item", 25))
                self.xp_total += xp_gain
                if self.xp_total >= self.current_level * 220:
                    self.current_level = min(99, self.current_level + 1)
                if item_name:
                    self.add_inventory_item(item_name)
                if ent.category == "npc":
                    self.health_percent = max(0.0, self.health_percent - 12.0)
                return f"Interacted with {ent.name} (+{xp_gain} XP)"

        # Bank booth interaction spot
        if 240 <= x <= 290 and 45 <= y <= 90:
            self.bank_open = True
            return "Opened bank interface"

        return f"Clicked ({x}, {y})"

    def handle_key(self, key: str) -> None:
        self.key_history.append(key)

    def add_inventory_item(self, item_name: str) -> bool:
        for idx, val in enumerate(self.inventory_slots):
            if val is None:
                self.inventory_slots[idx] = item_name
                return True
        return False

    def inventory_count(self) -> int:
        return sum(1 for s in self.inventory_slots if s is not None)

    def build_calibrated_profile(self, images_dir: Path) -> ServerProfile:
        """Generate calibration template PNGs from the simulator and return a ready ServerProfile."""
        sim_img_dir = images_dir / "sim-rsc-env"
        sim_img_dir.mkdir(parents=True, exist_ok=True)

        base_frame = self.render_frame()
        templates: dict[str, TemplateEntry] = {}

        for ent in self.entities:
            crop = base_frame[ent.y : ent.y + ent.height, ent.x : ent.x + ent.width]
            out = sim_img_dir / f"{ent.name}.png"
            cv2.imwrite(str(out), crop)
            templates[ent.name] = TemplateEntry(
                name=ent.name,
                category=ent.category,
                image_path=str(out),
                confidence_threshold=0.82,
                description=f"Simulated {ent.name} template",
            )

        # Capture food template from slot 0
        slot_w = INVENTORY_RECT.width // 5
        slot_h = INVENTORY_RECT.height // 6
        food_crop = base_frame[
            INVENTORY_RECT.y + 4 : INVENTORY_RECT.y + slot_h - 4,
            INVENTORY_RECT.x + 4 : INVENTORY_RECT.x + slot_w - 4,
        ]
        food_path = sim_img_dir / "food_lobster.png"
        cv2.imwrite(str(food_path), food_crop)
        templates["food_lobster"] = TemplateEntry(
            name="food_lobster",
            category="item",
            image_path=str(food_path),
            confidence_threshold=0.80,
            description="Simulated Lobster food item",
        )

        # Capture bank header template
        prev_bank = self.bank_open
        self.bank_open = True
        bank_frame = self.render_frame()
        bank_crop = bank_frame[BANK_RECT.y + 4 : BANK_RECT.y + 38, BANK_RECT.x + 8 : BANK_RECT.x + 250]
        bank_path = sim_img_dir / "bank_header.png"
        cv2.imwrite(str(bank_path), bank_crop)
        templates["bank_header"] = TemplateEntry(
            name="bank_header",
            category="bank",
            image_path=str(bank_path),
            confidence_threshold=0.82,
            description="Simulated Bank header",
        )
        self.bank_open = prev_bank

        # Capture unexpected interface template
        prev_unexp = self.unexpected_interface_open
        self.unexpected_interface_open = True
        unexp_frame = self.render_frame()
        unexp_crop = unexp_frame[160:220, 130:410]
        unexp_path = sim_img_dir / "unexpected_interface.png"
        cv2.imwrite(str(unexp_path), unexp_crop)
        templates["unexpected_interface"] = TemplateEntry(
            name="unexpected_interface",
            category="ui_unexpected",
            image_path=str(unexp_path),
            confidence_threshold=0.82,
            description="Unexpected modal overlay",
        )
        self.unexpected_interface_open = prev_unexp

        # Capture death banner template
        prev_dead = self.is_dead
        self.is_dead = True
        dead_frame = self.render_frame()
        dead_crop = dead_frame[165:225, 115:425]
        dead_path = sim_img_dir / "death_screen.png"
        cv2.imwrite(str(dead_path), dead_crop)
        templates["death_screen"] = TemplateEntry(
            name="death_screen",
            category="death",
            image_path=str(dead_path),
            confidence_threshold=0.82,
            description="Character death overlay",
        )
        self.is_dead = prev_dead

        return ServerProfile(
            profile_id="sim-rsc-env",
            name="Simulated RSC Environment (Offline Test)",
            description=(
                "Built-in deterministic RuneScape Classic simulator for testing "
                "recognition, safety stops, banking, combat, and skill modules offline."
            ),
            automation_permitted_acknowledged=True,
            window_title_pattern=self.window_title,
            is_simulated_profile=True,
            inventory_region=INVENTORY_RECT,
            inventory_rows=6,
            inventory_cols=5,
            health_region=HEALTH_RECT,
            health_bar_color_bgr=[48, 200, 56],
            bank_region=BANK_RECT,
            skill_interface_region=SKILL_RECT,
            chat_region=CHAT_RECT,
            templates=templates,
            interaction_points={
                "bank_booth": InteractionPoint("bank_booth", 265, 65, "left_click", "Simulated bank booth"),
                "bank_deposit_all": InteractionPoint("bank_deposit_all", 440, 336, "left_click", "Deposit all"),
                "bank_close": InteractionPoint("bank_close", 502, 72, "left_click", "Close bank"),
            },
            min_confidence=0.80,
        )
