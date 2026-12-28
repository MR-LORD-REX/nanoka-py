"""Light cone promotions, superimpositions, relic parts and set bonuses."""

from __future__ import annotations

from typing import Self

from pydantic import AliasChoices, Field, computed_field, model_validator

from .._images import image
from ..text import format_description
from .common import Details, GameData, Icon, LeveledEffect, Material, Number, PathDetails

_SLOTS = {1: "head", 2: "hands", 3: "body", 4: "feet", 5: "planar_sphere", 6: "link_rope"}


class LightConeStat(GameData):
    """One promotion tier with base stats, level limits, and ascension costs."""

    equipment_id: int
    promotion: int | None = None
    promotion_cost_list: list[Material] = Field(default_factory=list)
    player_level_require: int | None = None
    world_level_require: int | None = None
    max_level: int | None = None
    base_hp: Number | None = None
    base_hp_add: Number | None = None
    base_attack: Number | None = None
    base_attack_add: Number | None = None
    base_defence: Number | None = None
    base_defence_add: Number | None = None


class LightConeDetail(PathDetails):
    """A light cone with its superimposition effect, promotion stats and story."""

    refinements: LeveledEffect | None = None
    stats: list[LightConeStat] = Field(default_factory=list)

    @model_validator(mode="after")
    def _icon(self) -> Self:
        self.icon = image("lightconemediumicon", self.id)
        return self

    @computed_field
    @property
    def art(self) -> str:
        """Return the high-resolution light cone illustration URL."""
        return image("lightconemaxfigures", self.id)


class RelicPart(GameData):
    """A piece of a relic or planar ornament set."""

    id: int | None = None
    name: str | None = None
    desc: str | None = None
    story: str | None = None
    icon: Icon = None

    @computed_field
    @property
    def slot(self) -> str | None:
        """Return the slot name when the published ID encodes a known slot."""
        return _SLOTS.get((self.id or 0) % 10)


class RelicEffect(GameData):
    """Effect active when the required number of pieces are equipped."""

    pieces: int | None = None
    desc: str | None = None
    param_list: list[Number] = Field(
        default_factory=list, validation_alias=AliasChoices("param_list", "ParamList")
    )

    @property
    def description(self) -> str | None:
        """Return the set bonus with parameters expanded."""
        return format_description(self.desc, self.param_list) if self.desc else None


class RelicSetDetail(Details):
    """A complete set, keyed by part ID and required piece count."""

    parts: dict[str, RelicPart] = Field(default_factory=dict)
    require_num: dict[str, RelicEffect] = Field(default_factory=dict)

    @model_validator(mode="after")
    def _fill_keys(self) -> Self:
        for key, part in self.parts.items():
            if key.isdigit():
                part.id = int(key)
                if not part.icon:
                    part.icon = image("relicfigures", f"IconRelic_{self.id}_{part.id % 10}")
        for key, bonus in self.require_num.items():
            if key.isdigit():
                bonus.pieces = int(key)
        return self

    @property
    def effects(self) -> list[RelicEffect]:
        """Return bonuses in order of increasing piece count."""
        return sorted(self.require_num.values(), key=lambda effect: effect.pieces or 0)
