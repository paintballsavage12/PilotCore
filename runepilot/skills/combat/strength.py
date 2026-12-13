"""Strength skill module (Combat)."""

from __future__ import annotations

from runepilot.skills.base import SkillMethod
from runepilot.skills.combat.base_combat import BaseCombatSkill


class StrengthSkill(BaseCombatSkill):
    skill_id = "strength"
    display_name = "Strength"
    description = "Melee Strength training in Aggressive combat stance against calibrated NPCs."

    def available_methods(self) -> list[SkillMethod]:
        return [
            SkillMethod(
                "aggressive_goblins",
                "Aggressive Stance – Low-Lvl NPCs (Lvl 1+)",
                1,
                "npc_goblin",
                "Goblin",
                ["2H / Battleaxe", "Armour Set"],
                {"Food": 10},
                "Switch to Aggressive stance in your RSC client before launching.",
            ),
            SkillMethod(
                "aggressive_guards",
                "Aggressive Stance – Mid-Lvl NPCs (Lvl 40+)",
                40,
                "npc_guard",
                "Guard",
                ["Rune 2H / Battleaxe", "Armour Set"],
                {"Food": 20},
                "Calibrate NPC, health bar, and food templates.",
            ),
        ]
