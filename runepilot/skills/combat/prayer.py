"""Prayer skill module (Combat)."""

from __future__ import annotations

from runepilot.skills.base import SkillMethod
from runepilot.skills.combat.base_combat import BaseCombatSkill


class PrayerSkill(BaseCombatSkill):
    skill_id = "prayer"
    display_name = "Prayer"
    description = "Prayer training via bone collection/burying from calibrated NPCs."

    def available_methods(self) -> list[SkillMethod]:
        return [
            SkillMethod(
                "bury_bones_goblins",
                "Kill & Bury Bones – Low-Lvl NPCs (Lvl 1+)",
                1,
                "npc_goblin",
                "Bones",
                ["Melee Weapon"],
                {"Food": 8},
                "Calibrate NPC and ground/inventory bone templates on your server.",
            ),
            SkillMethod(
                "bury_big_bones",
                "Big Bones – Mid-Lvl NPCs (Lvl 30+)",
                30,
                "npc_guard",
                "Big Bones",
                ["Combat Gear"],
                {"Food": 16},
                "Requires server-specific calibration for big bone pickups.",
            ),
        ]
