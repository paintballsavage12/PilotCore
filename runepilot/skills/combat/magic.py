"""Magic skill module (Combat)."""

from __future__ import annotations

from runepilot.skills.base import SkillMethod
from runepilot.skills.combat.base_combat import BaseCombatSkill


class MagicSkill(BaseCombatSkill):
    skill_id = "magic"
    display_name = "Magic"
    description = "Magic training via combat spells or non-combat utility spells using calibrated runes."

    def available_methods(self) -> list[SkillMethod]:
        return [
            SkillMethod(
                "strike_spells",
                "Wind / Water / Earth / Fire Strike (Lvl 1+)",
                1,
                "npc_goblin",
                "Mind & Air Runes",
                ["Staff of Air"],
                {"Mind Runes": 200, "Food": 6},
                "Calibrate spellbook button and target NPC template.",
            ),
            SkillMethod(
                "bolt_blast_spells",
                "Bolt / Blast Combat Spells (Lvl 17+)",
                17,
                "npc_guard",
                "Chaos / Death Runes",
                ["Elemental Staff"],
                {"Chaos Runes": 250, "Food": 10},
                "Requires server-specific spellbook and rune count calibration.",
            ),
        ]
