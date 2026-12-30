"""Calendar classification and localized endgame detail retrieval."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import TypeVar

from ..._store import Document, JsonStore
from ...errors import DataError, InvalidArgumentError, NotFoundError
from ._catalogs import (
    ANOMALY,
    HALL,
    Mode,
    catalog_entries,
    check_catalog,
    search_term,
    validate_model,
)
from ._manifest import language, versions_for
from .models.common import CatalogEntry
from .models.endgame import (
    ApocalypticShadow,
    EndgameIDs,
    ForgottenHall,
    Odyssey,
    OdysseyDifficultyName,
    PureFiction,
    Schedule,
    Season,
)

S = TypeVar("S", bound=Season)
F = TypeVar("F", ForgottenHall, ApocalypticShadow, PureFiction)
_DIFFICULTIES: dict[OdysseyDifficultyName, int] = {
    "easy": 1,
    "normal": 2,
    "hard": 3,
    "sojourner": 4,
}


def validate_stage(stage: int | None, maximum: int) -> None:
    if stage is not None and (type(stage) is not int or not 1 <= stage <= maximum):
        raise InvalidArgumentError(f"stage must be an integer from 1 to {maximum}, or None.")


def select_stage(season: F, stage: int | None) -> F:
    if stage is None:
        return season
    main = [floor for floor in season.level if not floor.pre_id]
    if stage > len(main):
        raise NotFoundError(f"Season {season.id} in {season.version} has no stage {stage}.")
    included = {main[stage - 1].id}
    # Continuations can themselves have continuations, even out of document order.
    while True:
        descendants = {floor.id for floor in season.level if floor.pre_id in included}
        if descendants <= included:
            break
        included.update(descendants)
    return season.model_copy(update={"level": [s for s in season.level if s.id in included]})


def validate_difficulty(difficulty: OdysseyDifficultyName | None) -> None:
    if difficulty is not None and (
        not isinstance(difficulty, str) or difficulty not in _DIFFICULTIES
    ):
        raise InvalidArgumentError(f"difficulty must be None or one of {list(_DIFFICULTIES)}.")


def select_difficulty(season: Odyssey, difficulty: OdysseyDifficultyName | None) -> Odyssey:
    if difficulty is None:
        return season
    selected = [entry for entry in season.difficulty if entry.id == _DIFFICULTIES[difficulty]]
    if not selected:
        raise NotFoundError(
            f"Odyssey season {season.id} in {season.version} has no {difficulty} difficulty."
        )
    return season.model_copy(update={"difficulty": selected})


def parse_calendar(data: Document) -> dict[str, Schedule]:
    return {
        key: validate_model(Schedule, {**row, "id": int(key)}, f"schedule {key}")
        for key, row in check_catalog(data).items()
    }


async def _catalog(store: JsonStore, mode: Mode[Season], build: str) -> dict[str, Schedule]:
    path = f"hsr/{build}/{mode.catalog}.json"
    value = await store.get(
        path, parse_calendar, optional=mode.optional, index_key=f"hsr/{build}/index.json"
    )
    return value or {}


def classify(
    schedules: list[Schedule], *, now: datetime, live: dict[str, Schedule] | None, anomaly: bool
) -> EndgameIDs:
    """Only official release dates can override the live-build fallback."""
    result = EndgameIDs(all=[], live=[], upcoming=[])
    inferred = None
    if anomaly and live:
        inferred = max(
            (s.id for s in live.values() if s.live_begin is None and s.live_end is None),
            default=None,
        )
    candidate = None
    for season in sorted(schedules, key=lambda item: item.id):
        result.all.append(season.id)
        start, end = season.live_begin, season.live_end
        official = live.get(str(season.id)) if live else None
        # A beta may omit an official window already published in the live build.
        if not (start and end) and official and official.live_begin and official.live_end:
            start, end = official.live_begin, official.live_end
        if start is not None and now < start:
            result.upcoming.append(season.id)
        elif end is not None and now >= end:
            continue
        elif start is not None and end is not None:
            result.live.append(season.id)
        elif live is not None and official is None:
            result.upcoming.append(season.id)
        elif season.id == inferred and start is None and end is None:
            candidate = season.id
    if not result.live and candidate is not None:
        result.live.append(candidate)
    return result


async def list_seasons(
    store: JsonStore, mode: Mode[Season], version: str | None, lang: str
) -> EndgameIDs:
    manifest = await versions_for(store)
    build = manifest.resolve(version)
    locale = language(lang, manifest)
    catalog = await _catalog(store, mode, build)
    schedules = list(catalog.values())
    live = None
    if build == manifest.live:
        live = catalog
    elif manifest.available.index(build) > manifest.available.index(manifest.live) and any(
        not season.live_begin or not season.live_end for season in schedules
    ):
        # Historical IDs removed from the live catalog must not become "upcoming".
        live = await _catalog(store, mode, manifest.live)
    result = classify(schedules, now=datetime.now(UTC), live=live, anomaly=mode == ANOMALY)
    result.entries = catalog_entries(
        {key: row.model_dump() for key, row in catalog.items()}, locale
    )
    return result


async def search_seasons(
    store: JsonStore, mode: Mode[Season], query: str, version: str | None, lang: str
) -> list[CatalogEntry]:
    """Search season names without reading details or the live fallback calendar."""
    term = search_term(query)
    manifest = await versions_for(store)
    build = manifest.resolve(version)
    locale = language(lang, manifest)
    catalog = await _catalog(store, mode, build)
    return catalog_entries({key: row.model_dump() for key, row in catalog.items()}, locale, term)


def parse_season(mode: Mode[S], schedule: Schedule, build: str, locale: str, data: Document) -> S:
    identifier = schedule.id
    path = f"hsr/{build}/{locale}/{mode.folder}/{identifier}.json"
    if isinstance(data, list):
        if mode != HALL or any(not isinstance(floor, dict) for floor in data):
            raise DataError(f"Invalid stage list in {path}.")
        fields = {"level": data}
        if data:
            fields.update({k: data[0][k] for k in ("begin_time", "end_time") if k in data[0]})
    else:
        fields = dict(data)
    if "id" in fields and str(fields["id"]) != str(identifier):
        raise DataError(f"Season ID mismatch in {path}.")
    name = fields.get("name") or getattr(schedule, locale, None) or schedule.en or schedule.zh
    if not name and isinstance(data, list) and data:
        name = data[0].get("group_name")
    return validate_model(
        mode.model,
        {
            **fields,
            "id": identifier,
            "name": name,
            "schedule": schedule,
            "version": build,
            "lang": locale,
        },
        path,
    )


async def fetch_season(
    store: JsonStore, mode: Mode[S], identifier: int, version: str | None, lang: str
) -> S:
    if type(identifier) is not int or not 0 < identifier < 10**20:
        raise InvalidArgumentError("Season IDs must be positive integers.")
    manifest = await versions_for(store)
    build = manifest.resolve(version)
    locale = language(lang, manifest)
    catalog = await _catalog(store, mode, build)
    key = str(identifier)
    if key not in catalog:
        raise NotFoundError(f"No {mode.catalog} season {identifier} in {build}.")
    path = f"hsr/{build}/{locale}/{mode.folder}/{identifier}.json"
    result = await store.get(path, lambda raw: parse_season(mode, catalog[key], build, locale, raw))
    assert result is not None
    return result
