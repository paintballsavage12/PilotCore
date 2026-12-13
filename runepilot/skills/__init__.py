"""Skill registry exposing all 18 standard RuneScape Classic skills."""

from __future__ import annotations

from runepilot.core.models import SkillCategory
from runepilot.skills.base import BaseSkillModule
from runepilot.skills.combat import (
    AttackSkill,
    DefenceSkill,
    HitsSkill,
    MagicSkill,
    PrayerSkill,
    RangedSkill,
    StrengthSkill,
)
from runepilot.skills.gathering import FishingSkill, MiningSkill, WoodcuttingSkill
from runepilot.skills.other import AgilitySkill, ThievingSkill
from runepilot.skills.production import (
    CookingSkill,
    CraftingSkill,
    FiremakingSkill,
    FletchingSkill,
    HerblawSkill,
    SmithingSkill,
)


class SkillRegistry:
    """Central registry for all 18 independent RSC skill modules."""

    def __init__(self) -> None:
        modules: list[BaseSkillModule] = [
            # Gathering (implemented first)
            MiningSkill(),
            FishingSkill(),
            WoodcuttingSkill(),
            # Combat (7)
            AttackSkill(),
            StrengthSkill(),
            DefenceSkill(),
            HitsSkill(),
            RangedSkill(),
            PrayerSkill(),
            MagicSkill(),
            # Production (6)
            SmithingSkill(),
            CookingSkill(),
            CraftingSkill(),
            FletchingSkill(),
            HerblawSkill(),
            FiremakingSkill(),
            # Other (2)
            AgilitySkill(),
            ThievingSkill(),
        ]
        self._by_id: dict[str, BaseSkillModule] = {m.skill_id: m for m in modules}

    def all_skills(self) -> list[BaseSkillModule]:
        return list(self._by_id.values())

    def by_category(self, category: SkillCategory) -> list[BaseSkillModule]:
        return [m for m in self._by_id.values() if m.category == category]

    def get(self, skill_id: str) -> BaseSkillModule | None:
        return self._by_id.get(skill_id)


__all__ = ["SkillRegistry", "BaseSkillModule"]
