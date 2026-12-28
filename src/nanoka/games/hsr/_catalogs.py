"""Catalog and localized detail paths shared by queries and bulk updates."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Generic, TypeVar

from pydantic import BaseModel, ValidationError

from ..._store import Document
from ...errors import DataError
from .models.endgame import Anomaly, ApocalypticShadow, ForgottenHall, Odyssey, PureFiction, Season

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
