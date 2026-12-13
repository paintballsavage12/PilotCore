"""Ranged skill module (Combat)."""

from __future__ import annotations

from runepilot.skills.base import SkillMethod
from runepilot.skills.combat.base_combat import BaseCombatSkill


class RangedSkill(BaseCombatSkill):
    skill_id = "ranged"
    display_name = "Ranged"
    description = "Ranged training with bows/crossbows and configurable safespot NPC targeting."

    def available_methods(self) -> list[SkillMethod]:
        return [
            SkillMethod(
                "shortbow_goblins",
                "Bow & Arrows – Safespot Low-Lvl NPCs (Lvl 1+)",
                1,
                "npc_goblin",
                "Goblin",
                ["Shortbow / Longbow", "Arrows"],
                {"Arrows": 300, "Food": 8},
                "Position at a safespot and capture NPC template.",
            ),
            SkillMethod(
                "longbow_guards",
                "Longbow – Safespot Mid-Lvl NPCs (Lvl 35+)",
                35,
                "npc_guard",
                "Guard",
                ["Maple/Yew/Magic Bow", "Steel/Mithril Arrows"],
                {"Arrows": 500, "Food": 12},
                "Verify arrow supply monitoring before starting.",
            ),
        ]
