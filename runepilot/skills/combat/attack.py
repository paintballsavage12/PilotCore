"""Attack skill module (Combat)."""

from __future__ import annotations

from runepilot.skills.base import SkillMethod
from runepilot.skills.combat.base_combat import BaseCombatSkill


class AttackSkill(BaseCombatSkill):
    skill_id = "attack"
    display_name = "Attack"
    description = "Melee Attack training in Accurate combat stance against calibrated NPCs."

    def available_methods(self) -> list[SkillMethod]:
        return [
            SkillMethod(
                "accurate_goblins",
                "Accurate Stance – Goblins / Low-Lvl NPCs (Lvl 1+)",
                1,
                "npc_goblin",
                "Goblin",
                ["Melee Weapon", "Armour Set"],
                {"Food": 10},
                "Select Accurate stance in-game and capture the NPC template.",
            ),
            SkillMethod(
                "accurate_guards",
                "Accurate Stance – Guards / Mid-Lvl NPCs (Lvl 40+)",
                40,
                "npc_guard",
                "Guard",
                ["Rune Weapon", "Armour Set"],
                {"Food": 20},
                "Verify health bar and food template before starting.",
            ),
        ]
