"""Catalog and localized detail paths shared by queries and bulk updates."""

from __future__ import annotations

import unicodedata
from dataclasses import dataclass
from typing import Any, Generic, TypeVar

from pydantic import BaseModel, ValidationError

from ..._store import Document
from ...errors import DataError, InvalidArgumentError
from ._manifest import LANGUAGES
from .models.common import CatalogEntry
from .models.endgame import Anomaly, ApocalypticShadow, ForgottenHall, Odyssey, PureFiction, Season
from .text import plain_text

M = TypeVar("M", bound=BaseModel)
S = TypeVar("S", bound=Season, covariant=True)


@dataclass(frozen=True, slots=True)
class Mode(Generic[S]):
    catalog: str
    folder: str
    model: type[S]
    optional: bool = False


HALL = Mode("maze", "maze", ForgottenHall)
ODYSSEY = Mode("maze_odyssey", "odyssey", Odyssey, optional=True)
SHADOW = Mode("maze_boss", "boss", ApocalypticShadow)
ANOMALY = Mode("maze_peak", "peak", Anomaly)
FICTION = Mode("maze_extra", "story", PureFiction, optional=True)
MODES: tuple[Mode[Season], ...] = (HALL, ODYSSEY, SHADOW, ANOMALY, FICTION)

Catalog = dict[str, dict[str, Any]]


def normalized_name(value: str) -> str:
    text = unicodedata.normalize("NFKC", plain_text(value)).casefold()
    return " ".join(text.split())


def search_term(query: str) -> str:
    """Validate and normalize a substring before loading any catalog."""
    if not isinstance(query, str) or not (term := normalized_name(query)):
        raise InvalidArgumentError("query must be a nonempty string.")
    return term


def catalog_entries(catalog: Catalog, locale: str, term: str | None = None) -> list[CatalogEntry]:
    """Return sorted IDs and display names, optionally matching a normalized substring."""
    entries = []
    for key, row in catalog.items():
        name = None
        for field in (locale, "item_name", "ItemName", "en", "name", *LANGUAGES):
            value = row.get(field)
            if isinstance(value, str) and (name := plain_text(value).strip()):
                break
            name = None
        if term is None or (name is not None and term in normalized_name(name)):
            entries.append(CatalogEntry(id=int(key), name=name))
    return sorted(entries, key=lambda entry: entry.id)


def check_catalog(value: Document) -> Catalog:
    if not isinstance(value, dict) or any(
        not isinstance(entry, dict)
        or len(key) > 20
        or not key.isascii()
        or not key.isdigit()
        or str(entry.get("id", key)) != key
        for key, entry in value.items()
    ):
        raise DataError("Expected a catalog keyed by numeric IDs with matching object entries.")
    return value


def validate_model(model: type[M], data: dict[str, Any], source: str) -> M:
    try:
        return model.model_validate(data)
    except ValidationError as exc:
        error = exc.errors(include_input=False, include_url=False)[0]
        raise DataError(f"Invalid {source} at {error['loc']}: {error['msg']}") from exc
