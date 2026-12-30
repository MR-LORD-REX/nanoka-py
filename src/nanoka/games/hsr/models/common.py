"""Shared fields used in character, equipment, item and encounter details."""

from typing import Annotated, Self

from pydantic import (
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    JsonValue,
    computed_field,
    model_validator,
)

from .._images import icon_url, image
from ..text import format_description

Icon = Annotated[str | None, BeforeValidator(icon_url)]
Number = float | int

_PATHS = {
    "knight": "preservation",
    "rogue": "hunt",
    "mage": "erudition",
    "shaman": "harmony",
    "warlock": "nihility",
    "warrior": "destruction",
    "memory": "remembrance",
    "priest": "abundance",
}
_RARITIES = {"Normal": 1, "NotNormal": 2, "Rare": 3, "VeryRare": 4, "SuperRare": 5}


class CatalogEntry(BaseModel):
    """A catalog ID and its plain-text display name, if published."""

    id: int
    name: str | None


class GameData(BaseModel):
    """Retain new provider fields when the game introduces a new mechanic."""

    model_config = ConfigDict(extra="allow", populate_by_name=True, allow_inf_nan=False)
    __pydantic_extra__: dict[str, JsonValue] = Field(init=False)


class Details(GameData):
    """Common metadata of an entry in a specific localized build."""

    id: int
    version: str
    lang: str
    name: str | None = None
    desc: str | None = None
    icon: Icon = None


class RankedDetails(Details):
    """An item, character, or light cone with a star rating."""

    rarity: str | int | None = None

    @computed_field
    @property
    def stars(self) -> int | None:
        """Return the number of stars if Nanoka supplied a known rarity."""
        label = str(self.rarity)
        return int(label[-1]) if label[-1:].isdigit() else _RARITIES.get(label)


class PathDetails(RankedDetails):
    """A character or light cone affiliated with a Path."""

    base_type: str | None = None

    @computed_field
    @property
    def path(self) -> str | None:
        """Return the English Path name in lowercase."""
        if not self.base_type:
            return None
        key = self.base_type.lower()
        return _PATHS.get(key, key)

    @computed_field
    @property
    def path_icon(self) -> str | None:
        """Return the Path icon URL."""
        return image("pathicon", self.base_type.lower()) if self.base_type else None


class Material(GameData):
    """A material quantity and the icon to use in a cost breakdown."""

    item_id: int
    item_num: int
    name: str | None = None
    rarity: str | None = None
    icon: Icon = None

    @model_validator(mode="after")
    def _icon(self) -> Self:
        if self.icon is None:
            self.icon = image("itemfigures", self.item_id)
        return self


class Effect(GameData):
    """A named effect with HSR description parameters."""

    id: int | None = None
    name: str | None = None
    desc: str | None = None
    param: list[Number] = Field(default_factory=list)
    param_list: list[Number] = Field(default_factory=list)
    tag: str | None = None
    level: int | None = None

    @property
    def description(self) -> str | None:
        """Return the effect text with known parameters substituted."""
        if self.desc is None:
            return None
        return format_description(self.desc, self.param_list or self.param)


class SkillLevel(GameData):
    """Parameter values at a single skill or superimposition level."""

    level: int | None = None
    param_list: list[Number] = Field(default_factory=list)


class LeveledEffect(GameData):
    """A skill or light cone effect with level-dependent descriptions."""

    name: str | None = None
    desc: str | None = None
    level: dict[str, SkillLevel] = Field(default_factory=dict)

    def description_at(self, level: int) -> str | None:
        """Render the description using a specific published level.

        Args:
            level: One-based skill level or superimposition rank.

        Returns:
            Text with known parameters filled in, or None for missing data.
        """
        entry = self.level.get(str(level))
        if entry is None or self.desc is None:
            return None
        return format_description(self.desc, entry.param_list)
