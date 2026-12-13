"""Combat skills package."""

from .attack import AttackSkill
from .defence import DefenceSkill
from .hits import HitsSkill
from .magic import MagicSkill
from .prayer import PrayerSkill
from .ranged import RangedSkill
from .strength import StrengthSkill

__all__ = [
    "AttackSkill",
    "StrengthSkill",
    "DefenceSkill",
    "HitsSkill",
    "RangedSkill",
    "PrayerSkill",
    "MagicSkill",
]
