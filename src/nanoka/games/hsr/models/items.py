"""Inventory entries and achievement series."""

from __future__ import annotations

from typing import Self

from pydantic import Field, JsonValue, computed_field, model_validator

from .common import Effect, GameData, Icon, RankedDetails


class ItemSource(GameData):
    """A place or activity that awards the item."""

    id: int | None = None
    name: str | None = None
    desc: str | None = None


class ItemDetail(RankedDetails):
    """An inventory entry from the full localized item catalog."""

    item_name: str | None = None
    item_desc: str | None = None
    item_bg_desc: str | None = None
    item_main_type: str | None = None
    item_sub_type: str | None = None
    rarity: str | None = None
    purpose_type: int | None = None
    inventory_display_tag: int | None = None
    item_group: int | None = None
    is_visible: bool | None = None
    is_show_red_dot: bool | None = None
    pile_limit: int | None = None
    sell_type: str | None = None
    use_method: str | None = None
    item_icon_path: Icon = None
    item_figure_icon_path: Icon = None
    item_currency_icon_path: Icon = None
    item_avatar_icon_path: Icon = None
    item_comefrom: list[ItemSource] = Field(default_factory=list)
    custom_data_list: list[JsonValue] = Field(default_factory=list)
    return_item_id_list: list[JsonValue] = Field(default_factory=list)

    @model_validator(mode="after")
    def _display(self) -> Self:
        self.name = self.item_name or self.name
        self.desc = self.item_desc or self.item_bg_desc or self.desc
        self.icon = (
            self.item_figure_icon_path
            or self.item_icon_path
            or self.item_currency_icon_path
            or self.item_avatar_icon_path
            or self.icon
        )
        return self


class Achievement(Effect):
    """An individual objective, its rarity, and visibility condition."""

    id: int
    rarity: str | None = None
    show_type: str | None = None


class AchievementSeries(GameData):
    """An ordered category containing achievement entries."""

    id: int
    priority: int | None = None
    name: str | None = None
    achievements: list[Achievement] = Field(alias="list")


class Achievements(GameData):
    """The entire achievement catalog for one build."""

    version: str
    lang: str
    series: list[AchievementSeries]

    @computed_field
    @property
    def count(self) -> int:
        """Return the total number of achievements in all series."""
        return sum(len(series.achievements) for series in self.series)
