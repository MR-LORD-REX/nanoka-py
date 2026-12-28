"""Monster templates, variant statistics, skills, phases and drops."""

from __future__ import annotations

from typing import Self

from pydantic import Field, computed_field, model_validator

from .._images import image
from .common import Details, Effect, GameData, Icon, Number


class Resistance(GameData):
    """One elemental damage resistance ratio."""

    damage_type: str
    value: Number


class MonsterSkill(GameData):
    """Attack or special mechanic of a monster variant."""

    id: int | None = None
    skill_name: str | None = None
    skill_desc: str | None = None
    damage_type: str | None = None
    sp_hit_base: Number | str | None = None
    extra: dict[str, Effect] = Field(default_factory=dict)


class MonsterVariant(GameData):
    """A stage-specific variant with its unapplied scaling factors."""

    id: int
    attack_modify_ratio: Number | None = None
    defence_modify_ratio: Number | None = None
    hp_modify_ratio: Number | None = None
    speed_modify_ratio: Number | None = None
    speed_modify_value: Number | None = None
    stance_modify_ratio: Number | None = None
    stance_modify_value: Number | None = None
    hard_level_group: int | None = None
    elite_group: int | None = None
    stance_weak_list: list[str] = Field(default_factory=list)
    damage_type_resistance: list[Resistance] = Field(default_factory=list)
    skill_list: list[MonsterSkill | int] = Field(default_factory=list)


class MonsterPhase(GameData):
    """HP scaling for a phase of a multi-phase enemy."""

    phase_num: int
    phase_max_hp_ratio: Number


class DropItem(GameData):
    """An item in the displayed drop pool."""

    item_id: int

    @computed_field
    @property
    def icon(self) -> str:
        """Return the reward's item icon URL."""
        return image("itemfigures", self.item_id)


class DropTable(GameData):
    """Enemy rewards for a particular world level."""

    monster_template_id: int | None = None
    world_level: int | None = None
    avatar_exp_reward: int | None = None
    display_item_list: list[DropItem] = Field(default_factory=list)


class MonsterDetail(Details):
    """A monster and its variants, including optional phase and reward data."""

    monster_camp_id: int | None = None
    attack_base: Number | None = None
    critical_damage_base: Number | None = None
    defence_base: Number | None = None
    hp_base: Number | None = None
    speed_base: Number | None = None
    initial_delay_ratio: Number | None = None
    minimum_fatigue_ratio: Number | None = None
    rank: str | None = None
    stance_base: Number | None = None
    stance_count: int | None = None
    status_resistance_base: Number | None = None
    image_path: Icon = None
    child: list[MonsterVariant] = Field(default_factory=list)
    drop: list[DropTable] = Field(default_factory=list)
    max_monster_phase: int | None = None
    phase_list: list[MonsterPhase] = Field(default_factory=list)
    weak: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def _icon(self) -> Self:
        if self.image_path:
            self.icon = self.image_path.replace("/monsterfigure/", "/monstermiddleicon/")
        return self

    @property
    def variants(self) -> list[MonsterVariant]:
        """Return all stage variants of this monster."""
        return self.child

    def variant(self, identifier: int) -> MonsterVariant | None:
        """Find the variant referenced by an encounter.

        Args:
            identifier: A monster ID from a stage or wave.

        Returns:
            The matching variant, or None if this build lacks that variant.
        """
        return next((record for record in self.child if record.id == identifier), None)

    @computed_field
    @property
    def weaknesses(self) -> list[str]:
        """Return lowercase catalog weaknesses or those of the first variant."""
        values = self.weak or (self.child[0].stance_weak_list if self.child else [])
        return [name.lower() for name in values]
