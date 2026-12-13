"""Herblaw skill module (Production — Classic RSC naming)."""

from __future__ import annotations

from runepilot.skills.base import SkillMethod
from runepilot.skills.production.base_production import BaseProductionSkill


class HerblawSkill(BaseProductionSkill):
    skill_id = "herblaw"
    display_name = "Herblaw"
    description = "Identifies herbs and mixes unfinished & completed RSC potions with banking."

    def available_methods(self) -> list[SkillMethod]:
        return [
            SkillMethod(
                "identify_herbs",
                "Identify Unidentified Herbs (Lvl 3+)",
                3,
                "anvil_station",
                "Unidentified Herbs",
                [],
                {"Herbs": 28},
                "Calibrate herb inventory templates and bank deposit point.",
            ),
            SkillMethod(
                "mix_potions",
                "Mix Potions – Herb + Vial + Secondary (Lvl 3+)",
                3,
                "anvil_station",
                "Herbs & Vials of Water",
                [],
                {"Vials": 14, "Herbs": 14},
                "Requires server-specific inventory item templates and banking calibration.",
            ),
        ]
