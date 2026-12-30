"""Endgame schedules, stages, waves, boss mechanics and rewards."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any, Literal, TypeAlias

from pydantic import BaseModel, Field, JsonValue, computed_field, field_validator

from .._images import image
from .common import CatalogEntry, Effect, GameData, Icon, Number

OdysseyDifficultyName: TypeAlias = Literal["easy", "normal", "hard", "sojourner"]


class EndgameIDs(BaseModel):
    """Season availability and named catalog entries, in ascending numeric order."""

    all: list[int]
    live: list[int]
    upcoming: list[int]
    entries: list[CatalogEntry] = Field(default_factory=list)


class Schedule(GameData):
    """A catalog entry with separate test and live time windows, normalized to UTC."""

    id: int
    en: str | None = None
    zh: str | None = None
    ja: str | None = None
    ko: str | None = None
    begin: datetime | None = None
    end: datetime | None = None
    live_begin: datetime | None = None
    live_end: datetime | None = None
    param: list[Number] = Field(default_factory=list)

    @field_validator("begin", "end", "live_begin", "live_end", mode="before")
    @classmethod
    def _empty_dates(cls, value: Any) -> Any:
        return None if value == "" else value

    @field_validator("begin", "end", "live_begin", "live_end")
    @classmethod
    def _utc(cls, value: datetime | None) -> datetime | None:
        if value is None:
            return None
        return value.astimezone(UTC) if value.tzinfo else value.replace(tzinfo=UTC)


class Wave(GameData):
    """A wave of monsters, preserving spawn order and duplicate IDs."""

    monster0: int | None = None
    monster1: int | None = None
    monster2: int | None = None
    monster3: int | None = None
    monster4: int | None = None
    monster_id: int | None = None
    param_list: list[Number] = Field(default_factory=list)

    @property
    def monster_ids(self) -> list[int]:
        """Return the occupied slots in order, including repeat spawns."""
        return [
            identifier
            for identifier in (
                self.monster0,
                self.monster1,
                self.monster2,
                self.monster3,
                self.monster4,
                self.monster_id,
            )
            if identifier is not None
        ]


class Invasion(GameData):
    """Additional encounter enemies and their contamination modifiers."""

    level: int | None = None
    desc: str | None = None
    maze_buff_id: int | None = None
    maze_buff_param: list[Number] = Field(default_factory=list)
    monster_param: list[Number] = Field(default_factory=list)
    monster_list: list[Wave] = Field(default_factory=list)
    monster_ids: list[int] = Field(default_factory=list)


class StageEvent(GameData):
    """One battle, including scaling group IDs and wave order."""

    stage_id: int | None = None
    stage_type: str | None = None
    stage_name: str | int | None = None
    hard_level_group: int | None = None
    level: int | None = None
    elite_group: int | None = None
    max_teammate_count: int | None = None
    battle_scoring_group: int | None = None
    monster_list: list[Wave] = Field(default_factory=list)
    monster_ids: list[int] = Field(default_factory=list)
    stage_config_data: list[dict[str, JsonValue]] = Field(default_factory=list)
    stage_ability_config: list[JsonValue] = Field(default_factory=list)
    level_lose_condition: list[JsonValue] = Field(default_factory=list)
    level_win_condition: list[JsonValue] = Field(default_factory=list)
    invasion: Invasion | None = None
    release: bool | None = None
    forbid_exit_battle: bool | None = None
    monster_warning_ratio: Number | None = None
    trial_avatar_list: list[int] = Field(default_factory=list)

    @property
    def all_monster_ids(self) -> list[int]:
        """Return distinct IDs referenced in ordinary and invasion waves."""
        ids = self.monster_ids.copy()
        for wave in self.monster_list:
            ids.extend(wave.monster_ids)
        if self.invasion:
            ids.extend(self.invasion.monster_ids)
            for wave in self.invasion.monster_list:
                ids.extend(wave.monster_ids)
        return list(dict.fromkeys(ids))


class InfiniteWave(GameData):
    """Repeating wave definition from Pure Fiction, Anomaly or Odyssey."""

    infinite_wave_id: int | None = None
    monster_group_id_list: list[int] = Field(default_factory=list)
    max_monster_count: int | None = None
    max_teammate_count: int | None = None
    ability: str | None = None
    param_list: list[Number] = Field(default_factory=list)
    clear_previous_ability: bool = False
    elite_group: int | None = None


class BossTag(Effect):
    """Boss mechanic, optionally containing further explanatory tags."""

    param_fix: list[Number] = Field(default_factory=list)
    skill_id: int | None = None
    child: list[BossTag] = Field(default_factory=list)


class BossPhase(GameData):
    """One boss phase with its strategy hints and skill IDs."""

    name: str | None = None
    desc: str | None = None
    answer: str | None = None
    difficulty: int | None = None
    skill_list: list[int] = Field(default_factory=list)


class BossConfig(GameData):
    """Apocalyptic Shadow difficulty parameters and mechanics."""

    difficulty: int | None = None
    difficulty_list: list[int] = Field(default_factory=list)
    tag_list: list[BossTag] = Field(default_factory=list)
    difficulty_guide_list: list[BossTag] = Field(default_factory=list)
    text_guide_list: list[str] = Field(default_factory=list)
    phase_list: list[BossPhase] = Field(default_factory=list)


class Challenge(GameData):
    """A score, cycle, or other objective."""

    name: str | None = None
    desc: str | None = None
    param: Number | list[Number] | None = None
    param_list: list[Number] = Field(default_factory=list)


class Stage(GameData):
    """A floor or continuation stage, with both halves preserved."""

    id: int
    name: str | None = None
    group_name: str | None = None
    desc: str | None = None
    param: list[Number] = Field(default_factory=list)
    begin_time: str | None = None
    end_time: str | None = None
    pre_id: int | None = None
    countdown: int | None = None
    challenge: list[Challenge] = Field(default_factory=list)
    challenge_special: list[Challenge] = Field(default_factory=list)
    damage_type: list[str] = Field(default_factory=list)
    damage_type1: list[str] = Field(default_factory=list)
    damage_type2: list[str] = Field(default_factory=list)
    maze_group_id1: int | None = None
    maze_group_id2: int | None = None
    npc_monster_id_list: list[int] = Field(default_factory=list)
    npc_monster_id_list1: list[int] = Field(default_factory=list)
    npc_monster_id_list2: list[int] = Field(default_factory=list)
    event_id_list: list[StageEvent] = Field(default_factory=list)
    event_id_list1: list[StageEvent] = Field(default_factory=list)
    event_id_list2: list[StageEvent] = Field(default_factory=list)
    infinite_list: dict[str, InfiniteWave] = Field(default_factory=dict)
    infinite_list1: dict[str, InfiniteWave] = Field(default_factory=dict)
    infinite_list2: dict[str, InfiniteWave] = Field(default_factory=dict)
    tag_list: list[BossTag] = Field(default_factory=list)
    boss_monster_id: int | None = None
    boss_monster_id1: int | None = None
    boss_monster_id2: int | None = None
    boss_monster_id_skill_list: list[int] = Field(default_factory=list)
    boss_monster_id1_skill_list: list[int] = Field(default_factory=list)
    boss_monster_id2_skill_list: list[int] = Field(default_factory=list)
    boss_monster_config: BossConfig | None = None
    boss_monster_config1: BossConfig | None = None
    boss_monster_config2: BossConfig | None = None

    @field_validator("challenge", "challenge_special", mode="before")
    @classmethod
    def _as_list(cls, value: Any) -> Any:
        return [value] if isinstance(value, dict) else value

    @property
    def events(self) -> list[StageEvent]:
        """Return battles in the order they appear in this floor."""
        return self.event_id_list + self.event_id_list1 + self.event_id_list2

    @property
    def monster_ids(self) -> list[int]:
        """Return distinct enemy references, including boss and infinite waves."""
        ids = [
            self.boss_monster_id,
            self.boss_monster_id1,
            self.boss_monster_id2,
            *self.npc_monster_id_list,
            *self.npc_monster_id_list1,
            *self.npc_monster_id_list2,
        ]
        for event in self.events:
            ids.extend(event.all_monster_ids)
        for mapping in (self.infinite_list, self.infinite_list1, self.infinite_list2):
            for wave in mapping.values():
                ids.extend(wave.monster_group_id_list)
        return list(dict.fromkeys(i for i in ids if i is not None))


class Season(GameData):
    """Fields common to all five season detail documents."""

    id: int
    name: str | None = None
    version: str
    lang: str
    schedule: Schedule
    begin_time: str | None = None
    end_time: str | None = None


class ForgottenHall(Season):
    """Forgotten Hall and Memory of Chaos stages."""

    level: list[Stage]

    @property
    def stages(self) -> list[Stage]:
        """Return this response's floors, including continuation records."""
        return self.level


class ApocalypticShadow(Season):
    """Apocalyptic Shadow boss fights and selectable buffs."""

    level: list[Stage]
    buff: Effect | None = None
    buff_list1: list[Effect] = Field(default_factory=list)
    buff_list2: list[Effect] = Field(default_factory=list)
    buff_list3: list[Effect] = Field(default_factory=list)

    @property
    def stages(self) -> list[Stage]:
        """Return this response's fights in provider order."""
        return self.level


class PureFiction(Season):
    """Pure Fiction waves and optional Cacophony effects."""

    level: list[Stage]
    buff: Effect | None = None
    option: list[Effect] = Field(default_factory=list)
    sub_option: list[Effect] = Field(default_factory=list)

    @property
    def stages(self) -> list[Stage]:
        """Return this response's stages, including continuation records."""
        return self.level


class AnomalyBoss(GameData):
    """Configuration of the higher-difficulty Anomaly boss encounter."""

    hard_name: str | None = None
    buff_list: list[Effect] = Field(default_factory=list)
    event_id_list: list[StageEvent] = Field(default_factory=list)
    tag_list: list[BossTag] = Field(default_factory=list)
    infinite_list: dict[str, InfiniteWave] = Field(default_factory=dict)


class Anomaly(Season):
    """Anomaly Arbitration knights and king."""

    pre_level: list[Stage]
    boss_level: Stage | None = None
    boss_config: AnomalyBoss | None = None

    @property
    def stages(self) -> list[Stage]:
        """Return preparation stages followed by the boss if available."""
        return self.pre_level + ([self.boss_level] if self.boss_level else [])


class FortuneAvatar(GameData):
    """A character's fortune level for one Odyssey."""

    id: int
    level: int

    @computed_field
    @property
    def icon(self) -> str:
        """Return a portrait URL."""
        return image("avatarroundicon", self.id)


class RewardItem(GameData):
    """One item granted for earning stars."""

    id: int
    name: str | None = None
    count: int

    @computed_field
    @property
    def icon(self) -> str:
        """Return the item icon URL."""
        return image("itemfigures", self.id)


class OdysseyReward(GameData):
    """An Odyssey star reward tier."""

    star: int
    hcoin: int = 0
    item_list: list[RewardItem] = Field(default_factory=list)


class OdysseyStage(Stage):
    """A journey node, its dependencies and objectives."""

    order: int | None = None
    pre_order: list[int] = Field(default_factory=list)
    buff: list[Effect] = Field(default_factory=list)
    debuff: list[Effect] = Field(default_factory=list)
    target: Challenge | None = None
    challenge_target: Challenge | None = None


class OdysseyDifficulty(GameData):
    """An Odyssey difficulty with its own journey map and party size."""

    id: int
    name: str | None = None
    avatar_count: int | None = None
    icon: Icon = None
    level: list[OdysseyStage]


class Odyssey(Season):
    """Odyssey restrictions, available characters, buffs, rewards and journeys."""

    icon: Icon = None
    ban_path: list[str] = Field(default_factory=list)
    ban_element: list[str] = Field(default_factory=list)
    trial_avatar: list[int] = Field(default_factory=list)
    exempt_avatar: list[int] = Field(default_factory=list)
    fortune_avatar: list[FortuneAvatar] = Field(default_factory=list)
    fortune: list[Effect] = Field(default_factory=list)
    benediction: list[Effect] = Field(default_factory=list)
    reward: list[OdysseyReward] = Field(default_factory=list)
    special_reward: list[OdysseyReward] = Field(default_factory=list)
    difficulty: list[OdysseyDifficulty]

    @property
    def stages(self) -> list[OdysseyStage]:
        """Return journeys for the difficulties included in this response."""
        return [stage for difficulty in self.difficulty for stage in difficulty.level]
