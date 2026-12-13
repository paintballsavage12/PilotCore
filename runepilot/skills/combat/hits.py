"""Hits skill module (Combat)."""

from __future__ import annotations

from runepilot.skills.base import SkillMethod
from runepilot.skills.combat.base_combat import BaseCombatSkill


class HitsSkill(BaseCombatSkill):
    skill_id = "hits"
    display_name = "Hits"
    description = "Hitpoints (Hits) training via sustained combat with automatic food monitoring."

    def available_methods(self) -> list[SkillMethod]:
        return [
            SkillMethod(
                "controlled_goblins",
                "Controlled Stance – Sustained Combat (Lvl 10+)",
                10,
                "npc_goblin",
                "Goblin",
                ["Balanced Melee Gear"],
                {"Food": 15},
                "Hits XP accrues alongside melee/ranged combat; calibrate health bar.",
            ),
            SkillMethod(
                "controlled_guards",
                "Controlled Stance – Higher-HP NPCs (Lvl 40+)",
                40,
                "npc_guard",
                "Guard",
                ["High-Defence Melee Gear"],
                {"Food": 24},
                "Configure minimum health threshold and food template.",
            ),
        ]
