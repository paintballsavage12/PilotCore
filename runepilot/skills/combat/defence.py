"""Defence skill module (Combat)."""

from __future__ import annotations

from runepilot.skills.base import SkillMethod
from runepilot.skills.combat.base_combat import BaseCombatSkill


class DefenceSkill(BaseCombatSkill):
    skill_id = "defence"
    display_name = "Defence"
    description = "Melee Defence training in Defensive combat stance against calibrated NPCs."

    def available_methods(self) -> list[SkillMethod]:
        return [
            SkillMethod(
                "defensive_goblins",
                "Defensive Stance – Low-Lvl NPCs (Lvl 1+)",
                1,
                "npc_goblin",
                "Goblin",
                ["Sword & Shield", "Armour Set"],
                {"Food": 10},
                "Select Defensive stance in-game before starting.",
            ),
            SkillMethod(
                "defensive_guards",
                "Defensive Stance – Mid-Lvl NPCs (Lvl 40+)",
                40,
                "npc_guard",
                "Guard",
                ["Rune Weapon & Kite Shield", "Armour Set"],
                {"Food": 20},
                "Calibrate NPC and food consumption thresholds.",
            ),
        ]
