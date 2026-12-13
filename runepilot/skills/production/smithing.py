"""Smithing skill module (Production)."""

from __future__ import annotations

from runepilot.skills.base import SkillMethod
from runepilot.skills.production.base_production import BaseProductionSkill


class SmithingSkill(BaseProductionSkill):
    skill_id = "smithing"
    display_name = "Smithing"
    description = "Smelts ores at a furnace or smiths bars at an anvil with automatic banking."

    def available_methods(self) -> list[SkillMethod]:
        return [
            SkillMethod(
                "anvil_bars",
                "Anvil Smithing – Bronze / Iron / Steel Bars (Lvl 1+)",
                1,
                "anvil_station",
                "Metal Bars",
                ["Hammer"],
                {"Bars": 25},
                "Capture the anvil template and bank booth interaction point.",
            ),
            SkillMethod(
                "furnace_smelting",
                "Furnace Smelting – Ores to Bars (Lvl 1+)",
                1,
                "anvil_station",
                "Copper & Tin / Iron / Coal",
                [],
                {"Ores": 28},
                "Calibrate furnace template and bank restock sequence.",
            ),
        ]
