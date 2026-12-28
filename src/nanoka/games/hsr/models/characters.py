"""Characters, their skills, traces, eidolons, stats, lore and build suggestions."""

from __future__ import annotations

from typing import Self

from pydantic import Field, JsonValue, computed_field, model_validator

from .._images import image
from .common import Effect, GameData, Icon, LeveledEffect, Material, Number, PathDetails


class VoiceActors(GameData):
    """Credited actors in each supported voice language."""

    english: str | None = None
    japanese: str | None = None
    chinese: str | None = None
    korean: str | None = None


class VoiceLine(GameData):
    """A localized spoken line or battle quote."""

    voice_id: int
    voice_title: str | None = None
    voice_m: str | None = None
    voice_f: str | None = None
    unlock_desc: str | None = None
    is_battle_voice: bool = False


class CharacterInfo(GameData):
    """Faction, voices and unlockable stories."""

    camp: str | None = None
    va: VoiceActors = Field(default_factory=VoiceActors)
    stories: dict[str, str | None] = Field(default_factory=dict)
    voicelines: list[VoiceLine] = Field(default_factory=list)


class SkillReference(Effect):
    """A skill description quoted in another ability."""

    avatar_id: int | None = None
    avatar_name: str | None = None
    skill_id: int | None = None
    extra: dict[str, Effect] = Field(default_factory=dict)


class DescriptionReference(GameData):
    """Replacement text for a skill reference token."""

    token: str
    format: str | None = None
    entries: list[SkillReference] = Field(default_factory=list)


class Eidolon(Effect):
    """A regular or additional unlock rank."""

    id: int
    icon: Icon = None
    bg_image_path: Icon = None
    unlock_cost: Material | None = None
    stance_damage_display: int | None = None
    video_id: int | None = None
    extra: dict[str, Effect] = Field(default_factory=dict)
    description_refs: list[DescriptionReference] = Field(default_factory=list)


class SkillLink(GameData):
    """Another character linked to a memosprite's skill."""

    link_avatar: int
    order: int | None = None
    figure: Icon = None


class CharacterSkill(LeveledEffect):
    """Combat or exploration skill, including alternate and summoned attacks."""

    id: int | None = None
    icon: Icon = None
    simple_desc: str | None = None
    type: str | None = None
    type_name: str | None = None
    tag: str | None = None
    sp_base: Number | None = None
    bp_need: Number | None = None
    bp_add: Number | None = None
    show_stance_list: list[Number] = Field(default_factory=list)
    related_ex_rank_id_list: list[int] = Field(default_factory=list)
    skill_combo_value_delta: Number | None = None
    elation_priority_value: int | None = None
    exclusive: bool = False
    link: SkillLink | None = None
    extra: dict[str, Effect] = Field(default_factory=dict)
    description_refs: list[DescriptionReference] = Field(default_factory=list)

    @property
    def max_level(self) -> int | None:
        """Return the highest published level."""
        return max((int(key) for key in self.level if key.isdigit()), default=None)


class StatBonus(GameData):
    """A trace's stat increase."""

    name: str | None = None
    property_type: str
    value: Number


class TraceLevel(GameData):
    """Unlock requirements, materials and bonuses at one trace level."""

    anchor: str | None = None
    point_id: int | None = None
    point_name: str | None = None
    point_desc: str | None = None
    point_trigger_key: int | str | None = None
    point_type: int | None = None
    avatar_promotion_limit: int | None = None
    avatar_level_limit: int | None = None
    default_unlock: bool = False
    icon: Icon = None
    max_level: int | None = None
    level_up_skill_id: list[int] = Field(default_factory=list)
    material_list: list[Material] = Field(default_factory=list)
    param_list: list[Number] = Field(default_factory=list)
    pre_point: list[int | str] = Field(default_factory=list)
    status_add_list: list[StatBonus] = Field(default_factory=list)
    extra: dict[str, Effect] = Field(default_factory=dict)


class AbilitySet(GameData):
    """Abilities shared by a character and each enhanced form."""

    skills: dict[str, CharacterSkill] = Field(default_factory=dict)
    ranks: dict[str, Eidolon] = Field(default_factory=dict)
    skill_trees: dict[str, dict[str, TraceLevel]] = Field(default_factory=dict)

    @model_validator(mode="after")
    def _match_trace_icons(self) -> Self:
        self._link_icons(self.skills)
        return self

    def _link_icons(self, skills: dict[str, CharacterSkill]) -> None:
        by_type: dict[str, str] = {}
        for levels in self.skill_trees.values():
            for trace in levels.values():
                for identifier in trace.level_up_skill_id:
                    skill = skills.get(str(identifier))
                    if skill and trace.icon:
                        skill.icon = skill.icon or trace.icon
                        if skill.type:
                            by_type.setdefault(skill.type, skill.icon)
        for key, skill in skills.items():
            if skill.id is None and key.isdigit():
                skill.id = int(key)
            if skill.type and not skill.icon:
                skill.icon = by_type.get(skill.type)

    @property
    def eidolons(self) -> list[Eidolon]:
        """Return regular eidolons in rank order."""
        return sorted(self.ranks.values(), key=lambda rank: rank.id)


class EnhancedForm(AbilitySet):
    """A kit revision with updated abilities and explanatory text."""

    descs: list[str | None] = Field(default_factory=list)
    change_rank_list: dict[str, JsonValue] = Field(default_factory=dict)
    change_skill_tree_list: dict[str, JsonValue] = Field(default_factory=dict)


class Memosprite(GameData):
    """A summoned companion with inherited stats and independent skills."""

    name: str | None = None
    icon: Icon = None
    aggro: int | None = None
    hp_base: str | Number | None = None
    hp_inherit: str | Number | None = None
    hp_skill: int | None = None
    speed_base: str | Number | None = None
    speed_inherit: str | Number | None = None
    skills: dict[str, CharacterSkill] = Field(default_factory=dict)


class CharacterStat(GameData):
    """Base stats, per-level increments and costs for one ascension tier."""

    attack_base: Number | None = None
    attack_add: Number | None = None
    defence_base: Number | None = None
    defence_add: Number | None = None
    hp_base: Number | None = None
    hp_add: Number | None = None
    speed_base: Number | None = None
    critical_chance: Number | None = None
    critical_damage: Number | None = None
    base_aggro: Number | None = None
    cost: list[Material] = Field(default_factory=list)
    promotion: int | None = None


class MainStat(GameData):
    """One recommended relic main stat."""

    relic_type: str
    property_type: str


class RelicBuild(GameData):
    """Recommended relic sets, main stats and substats."""

    avatar_id: int | None = None
    set4_id_list: list[int] = Field(default_factory=list)
    set2_id_list: list[int] = Field(default_factory=list)
    property_list: list[MainStat] = Field(default_factory=list)
    property_list3: list[str] = Field(default_factory=list)
    property_list4: list[str] = Field(default_factory=list)
    property_list5: list[str] = Field(default_factory=list)
    property_list6: list[str] = Field(default_factory=list)
    sub_affix_property_list: list[str] = Field(default_factory=list)
    score_rank_list: list[Number] = Field(default_factory=list)
    local_critical_chance: Number | None = None


class Team(GameData):
    """A team suggestion with optional substitutions by slot."""

    avatar_id: int | None = None
    team_id: int | None = None
    position: int | None = None
    member_list: list[int] = Field(default_factory=list)
    backup_list1: list[int] = Field(default_factory=list)
    backup_list2: list[int] = Field(default_factory=list)
    backup_list3: list[int] = Field(default_factory=list)
    backup_group_list1: list[int] = Field(default_factory=list)
    backup_group_list2: list[int] = Field(default_factory=list)
    backup_group_list3: list[int] = Field(default_factory=list)


class CharacterGeneral(PathDetails):
    """Scalar character details, metadata and image URLs without nested kit data."""

    avatar_vo_tag: str | None = None
    sp_need: int | None = None
    damage_type: str | None = None
    release: int | None = None

    @model_validator(mode="after")
    def _portrait(self) -> Self:
        self.icon = image("avatarshopicon", self.id)
        return self

    @computed_field
    @property
    def round_icon(self) -> str:
        """Return the round portrait URL."""
        return image("avatarroundicon", self.id)

    @computed_field
    @property
    def art(self) -> str:
        """Return the full splash illustration URL."""
        return image("avatardrawcard", self.id)

    @computed_field
    @property
    def element(self) -> str | None:
        """Return the lowercase damage type."""
        return self.damage_type.lower() if self.damage_type else None

    @computed_field
    @property
    def element_icon(self) -> str | None:
        """Return the damage-type icon URL."""
        return image("element", self.element) if self.element else None


class CharacterDetail(CharacterGeneral, AbilitySet):
    """A complete character snapshot with art URLs and unmodified skill parameters."""

    chara_info: CharacterInfo = Field(default_factory=CharacterInfo)
    ex_ranks: dict[str, Eidolon] = Field(default_factory=dict)
    enhanced: dict[str, EnhancedForm] = Field(default_factory=dict)
    memosprite: Memosprite | None = None
    unique: dict[str, SkillReference] = Field(default_factory=dict)
    stats: dict[str, CharacterStat] = Field(default_factory=dict)
    relics: RelicBuild | None = None
    lightcones: list[int] = Field(default_factory=list)
    teams: list[Team] = Field(default_factory=list)
    skin: dict[str, str | None] = Field(default_factory=dict)

    @model_validator(mode="after")
    def _images(self) -> Self:
        if self.memosprite:
            self._link_icons(self.memosprite.skills)
        for rank, entry in self.ranks.items():
            if not entry.bg_image_path and rank.isdigit():
                entry.bg_image_path = image(
                    f"rank/_dependencies/textures/{self.id}", f"{self.id}_Rank_{rank}"
                )
        return self
