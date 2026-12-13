"""Fletching skill module (Production)."""

from __future__ import annotations

from runepilot.skills.base import SkillMethod
from runepilot.skills.production.base_production import BaseProductionSkill


class FletchingSkill(BaseProductionSkill):
    skill_id = "fletching"
    display_name = "Fletching"
    description = "Carves logs into arrow shafts and unstrung bows, strings bows, and fletches arrows."

    def available_methods(self) -> list[SkillMethod]:
        return [
            SkillMethod(
                "carve_logs",
                "Carve Logs – Shafts / Shortbows / Longbows (Lvl 1+)",
                1,
                "anvil_station",
                "Logs / Oak / Willow / Yew",
                ["Knife"],
                {"Logs": 28},
                "Calibrate knife/log inventory slots and RSC dialogue options.",
            ),
            SkillMethod(
                "string_bows",
                "String Unstrung Bows (Lvl 5+)",
                5,
                "anvil_station",
                "Unstrung Bows & Bowstrings",
                [],
                {"Unstrung Bows": 14, "Bowstrings": 14},
                "Requires server-specific bank withdrawal and item-use calibration.",
            ),
        ]
