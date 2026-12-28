"""Small typed character responses for individual top-level sections."""

from typing import Literal, TypeAlias

from pydantic import Field

from ....models import Comparison
from .characters import (
    CharacterGeneral,
    CharacterInfo,
    CharacterSkill,
    CharacterStat,
    Eidolon,
    EnhancedForm,
    Memosprite,
    RelicBuild,
    SkillReference,
    Team,
    TraceLevel,
)
from .common import GameData

CharacterSection: TypeAlias = Literal[
    "general",
    "chara_info",
    "skills",
    "ranks",
    "skill_trees",
    "ex_ranks",
    "enhanced",
    "memosprite",
    "unique",
    "stats",
    "relics",
    "lightcones",
    "teams",
    "skin",
]


class CharacterSectionData(GameData):
    """Identity and localized build of a selected character section."""

    id: int
    version: str
    lang: str


class CharacterCharaInfo(CharacterSectionData):
    """Character lore, voice actors, stories and voice lines."""

    chara_info: CharacterInfo = Field(default_factory=CharacterInfo)


class CharacterSkills(CharacterSectionData):
    """Character combat skills with their linked icon URLs."""

    skills: dict[str, CharacterSkill] = Field(default_factory=dict)


class CharacterRanks(CharacterSectionData):
    """Character eidolons with their icon and background art URLs."""

    ranks: dict[str, Eidolon] = Field(default_factory=dict)

    @property
    def eidolons(self) -> list[Eidolon]:
        """Return regular eidolons in rank order."""
        return sorted(self.ranks.values(), key=lambda rank: rank.id)


class CharacterSkillTrees(CharacterSectionData):
    """Character trace levels, materials and bonuses."""

    skill_trees: dict[str, dict[str, TraceLevel]] = Field(default_factory=dict)


class CharacterExRanks(CharacterSectionData):
    """Additional character unlock ranks."""

    ex_ranks: dict[str, Eidolon] = Field(default_factory=dict)


class CharacterEnhanced(CharacterSectionData):
    """Enhanced character forms and their revised kits."""

    enhanced: dict[str, EnhancedForm] = Field(default_factory=dict)


class CharacterMemosprite(CharacterSectionData):
    """A character's summoned companion, when one is published."""

    memosprite: Memosprite | None = None


class CharacterUnique(CharacterSectionData):
    """Referenced abilities and explanatory skill effects."""

    unique: dict[str, SkillReference] = Field(default_factory=dict)


class CharacterStats(CharacterSectionData):
    """Character base stats and ascension costs."""

    stats: dict[str, CharacterStat] = Field(default_factory=dict)


class CharacterRelics(CharacterSectionData):
    """Recommended relic sets and stat choices, when published."""

    relics: RelicBuild | None = None


class CharacterLightcones(CharacterSectionData):
    """Recommended light cone IDs."""

    lightcones: list[int] = Field(default_factory=list)


class CharacterTeams(CharacterSectionData):
    """Recommended teams and substitutions."""

    teams: list[Team] = Field(default_factory=list)


class CharacterSkin(CharacterSectionData):
    """Published character skin details."""

    skin: dict[str, str | None] = Field(default_factory=dict)


CharacterSectionDetail: TypeAlias = (
    CharacterGeneral
    | CharacterCharaInfo
    | CharacterSkills
    | CharacterRanks
    | CharacterSkillTrees
    | CharacterExRanks
    | CharacterEnhanced
    | CharacterMemosprite
    | CharacterUnique
    | CharacterStats
    | CharacterRelics
    | CharacterLightcones
    | CharacterTeams
    | CharacterSkin
)

CharacterSectionComparison: TypeAlias = (
    Comparison[CharacterGeneral]
    | Comparison[CharacterCharaInfo]
    | Comparison[CharacterSkills]
    | Comparison[CharacterRanks]
    | Comparison[CharacterSkillTrees]
    | Comparison[CharacterExRanks]
    | Comparison[CharacterEnhanced]
    | Comparison[CharacterMemosprite]
    | Comparison[CharacterUnique]
    | Comparison[CharacterStats]
    | Comparison[CharacterRelics]
    | Comparison[CharacterLightcones]
    | Comparison[CharacterTeams]
    | Comparison[CharacterSkin]
)
