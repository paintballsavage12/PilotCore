"""Crafting skill module (Production)."""

from __future__ import annotations

from runepilot.skills.base import SkillMethod
from runepilot.skills.production.base_production import BaseProductionSkill


class CraftingSkill(BaseProductionSkill):
    skill_id = "crafting"
    display_name = "Crafting"
    description = "Crafts leather, flax/bowstrings, gems, and jewellery with bank restocking."

    def available_methods(self) -> list[SkillMethod]:
        return [
            SkillMethod(
                "leather_crafting",
                "Leather Armour Crafting (Lvl 1+)",
                1,
                "anvil_station",
                "Soft Leather",
                ["Needle"],
                {"Thread": 50, "Leather": 26},
                "Calibrate crafting menu options and bank booth on your server.",
            ),
            SkillMethod(
                "flax_spinning",
                "Spinning Wheel – Flax to Bowstring (Lvl 10+)",
                10,
                "anvil_station",
                "Flax",
                [],
                {"Flax": 28},
                "Calibrate spinning wheel template and bank interaction points.",
            ),
        ]
