"""Cooking skill module (Production)."""

from __future__ import annotations

from runepilot.skills.base import SkillMethod
from runepilot.skills.production.base_production import BaseProductionSkill


class CookingSkill(BaseProductionSkill):
    skill_id = "cooking"
    display_name = "Cooking"
    description = "Cooks raw fish and meats on a calibrated cooking range or fire with banking."

    def available_methods(self) -> list[SkillMethod]:
        return [
            SkillMethod(
                "range_fish",
                "Range Cooking – Raw Fish (Lvl 1+)",
                1,
                "range_station",
                "Raw Shrimps / Trout / Lobster",
                [],
                {"Raw Fish": 28},
                "Capture the cooking range template and nearest bank booth.",
            ),
            SkillMethod(
                "fire_cooking",
                "Campfire Cooking (Lvl 1+)",
                1,
                "range_station",
                "Raw Fish",
                [],
                {"Raw Fish": 28},
                "Requires server-specific fire template calibration.",
            ),
        ]
