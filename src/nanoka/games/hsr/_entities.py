"""Entity lookup and comparison using the same ID across localized snapshots."""

from __future__ import annotations

from dataclasses import dataclass
from functools import partial
from typing import Any, Generic, TypeVar

from pydantic.alias_generators import to_snake

from ..._compare import changes
from ..._store import Document, JsonStore
from ...errors import (
    AmbiguousNameError,
    CacheMissError,
    DataError,
    InvalidArgumentError,
    NotFoundError,
    VersionError,
)
from ...models import Comparison
from ._catalogs import Catalog, catalog_entries, check_catalog, normalized_name, validate_model
from ._manifest import LANGUAGES, language, versions_for
from .models.characters import CharacterDetail
from .models.common import CatalogEntry, Details
from .models.equipment import LightConeDetail, RelicSetDetail
from .models.items import Achievements, ItemDetail
from .models.monsters import MonsterDetail

Selector = str | tuple[str, str] | None
T = TypeVar("T", bound=Details)


@dataclass(frozen=True, slots=True)
class Entity(Generic[T]):
    kind: str
    model: type[T]
    comparison: type[Comparison[T]]


CHARACTER = Entity("character", CharacterDetail, Comparison[CharacterDetail])
LIGHTCONE = Entity("lightcone", LightConeDetail, Comparison[LightConeDetail])
ITEM = Entity("item", ItemDetail, Comparison[ItemDetail])
RELICSET = Entity("relicset", RelicSetDetail, Comparison[RelicSetDetail])
MONSTER = Entity("monster", MonsterDetail, Comparison[MonsterDetail])
ENTITIES: tuple[Entity[Any], ...] = (CHARACTER, LIGHTCONE, RELICSET, MONSTER)


def _identifier(value: int | str) -> str | int:
    if isinstance(value, str):
        value = value.strip()
        if value and not (value.isascii() and value.isdigit()):
            normalized = normalized_name(value)
            if normalized:
                return normalized
        elif value and len(value) <= 20:
            value = int(value)
    if type(value) is int and 0 < value < 10**20:
        return value
    raise InvalidArgumentError("Provide a positive integer ID or a nonempty name.")


async def _catalog(store: JsonStore, kind: str, build: str, lang: str) -> Catalog:
    prefix = f"hsr/{build}/"
    value: Catalog | None
    if kind == "item":
        validate = partial(check_items, build, lang)
        try:
            value = await store.get(
                f"{prefix}{lang}/item_all.json",
                check_catalog,
                optional=True,
                index_key=prefix + "index.json",
                check_download=validate,
            )
        except CacheMissError:
            # A cached legacy summary also supports offline item lookups.
            value = None
        if value is None:
            value = await store.get(
                f"{prefix}{lang}/item.json", check_catalog, check_download=validate
            )
    else:
        value = await store.get(f"{prefix}{kind}.json", check_catalog)
    assert value is not None
    return value


async def list_entities(
    store: JsonStore, spec: Entity[T], version: str | None, lang: str, term: str | None = None
) -> list[CatalogEntry]:
    """Read names directly from one catalog without fetching individual details."""
    manifest = await versions_for(store)
    build = manifest.resolve(version)
    locale = language(lang, manifest)
    catalog = await _catalog(store, spec.kind, build, locale)
    return catalog_entries(catalog, locale, term)


def _match(catalogs: list[Catalog], name: str, lang: str) -> int | None:
    # Prefer exact matches in the requested locale before consulting translations.
    for fields in ((lang, "item_name", "ItemName", "name"), LANGUAGES):
        ids = {
            int(key)
            for catalog in catalogs
            for key, entry in catalog.items()
            if any(
                isinstance(text := entry.get(field), str) and normalized_name(text) == name
                for field in fields
            )
        }
        if len(ids) > 1:
            raise AmbiguousNameError(name, list(ids))
        if ids:
            return ids.pop()
    return None


def _monster_template(catalogs: list[Catalog], identifier: int) -> int:
    # Encounter waves use variant IDs. Nanoka publishes one document per parent.
    if any(str(identifier) in catalog for catalog in catalogs):
        return identifier
    parents: set[int] = set()
    for catalog in catalogs:
        for key, entry in catalog.items():
            children = entry.get("child") or []
            if not isinstance(children, list):
                raise DataError(f"Invalid variant list for monster {key}.")
            if identifier in children:
                parents.add(int(key))
    if len(parents) > 1:
        raise DataError(f"Monster variant {identifier} has multiple templates: {sorted(parents)}.")
    return parents.pop() if parents else identifier


def _item_fields(row: dict[str, Any]) -> dict[str, Any]:
    if any(key[:1].isupper() for key in row):
        row = {to_snake(key): v for key, v in row.items()}
        if "item_come_from" in row:
            row["item_comefrom"] = row.pop("item_come_from")
    return row


def check_items(build: str, lang: str, items: Catalog) -> None:
    """Validate a new item file once, then parse only the requested item on reads."""
    for key, row in items.items():
        parse_detail(ITEM, build, int(key), row, lang, row)


def parse_detail(
    spec: Entity[T], build: str, entry_id: int, row: dict[str, Any], lang: str, raw: Document
) -> T:
    source = f"hsr/{build}/{lang}/{spec.kind}/{entry_id}.json"
    if not isinstance(raw, dict) or not raw:
        raise DataError(f"Expected a nonempty detail object at {source}.")
    if spec.kind == "item":
        fields = _item_fields(raw)
        source = f"hsr/{build}/{lang} item catalog (item {entry_id})"
    else:
        fields = dict(raw)
        if not fields.get("name"):
            fields["name"] = row.get(lang) or row.get("en") or row.get("name")
        if spec.kind in ("character", "lightcone"):
            fields.setdefault("rarity", row.get("rank"))
            fields.setdefault("base_type", row.get("baseType"))
        if spec.kind == "character":
            fields.setdefault("damage_type", row.get("damageType"))
            fields.setdefault("release", row.get("release"))
            if fields.get("memosprite") == {}:
                fields["memosprite"] = None
        if spec.kind == "relicset":
            fields.setdefault("icon", row.get("icon"))
        if spec.kind == "monster":
            fields.setdefault("image_path", row.get("icon"))
            fields.setdefault("weak", row.get("weak") or [])
    if "id" in fields and str(fields["id"]) != str(entry_id):
        raise DataError(f"ID mismatch in {source}.")
    return validate_model(
        spec.model, {**fields, "id": entry_id, "version": build, "lang": lang}, source
    )


async def _snapshot(
    store: JsonStore, spec: Entity[T], build: str, lang: str, entry_id: int, row: dict[str, Any]
) -> T:
    if spec.kind == "item":
        return parse_detail(spec, build, entry_id, row, lang, row)
    key = f"hsr/{build}/{lang}/{spec.kind}/{entry_id}.json"
    parsed = await store.get(key, lambda raw: parse_detail(spec, build, entry_id, row, lang, raw))
    assert parsed is not None
    return parsed


async def fetch(
    store: JsonStore, spec: Entity[T], identifier: int | str, versions: Selector, lang: str
) -> T | Comparison[T]:
    query = _identifier(identifier)
    if isinstance(versions, tuple) and (
        len(versions) != 2 or not all(isinstance(v, str) for v in versions)
    ):
        raise VersionError("A comparison requires exactly two version strings.")
    manifest = await versions_for(store)
    locale = language(lang, manifest)
    if isinstance(versions, tuple):
        builds = [manifest.resolve(v) for v in versions]
    else:
        builds = [manifest.resolve(versions)]
    catalogs = [await _catalog(store, spec.kind, build, locale) for build in builds]
    entry_id = query if isinstance(query, int) else _match(catalogs, query, locale)
    if spec.kind == "monster" and isinstance(query, int):
        entry_id = _monster_template(catalogs, query)
    if entry_id is None or not any(str(entry_id) in catalog for catalog in catalogs):
        raise NotFoundError(f"No {spec.kind} matches {identifier!r} in {builds} ({locale}).")
    entries = [
        await _snapshot(store, spec, build, locale, entry_id, catalog[str(entry_id)])
        if str(entry_id) in catalog
        else None
        for build, catalog in zip(builds, catalogs, strict=True)
    ]
    if len(builds) == 1:
        assert entries[0] is not None
        return entries[0]
    before, after = entries
    return spec.comparison(
        versions=(builds[0], builds[1]), before=before, after=after, changes=changes(before, after)
    )


def parse_achievements(data: Document, build: str, locale: str) -> Achievements:
    key = f"hsr/{build}/{locale}/achievement/achievement.json"
    groups = [{**row, "id": int(k)} for k, row in check_catalog(data).items()]
    return validate_model(Achievements, {"version": build, "lang": locale, "series": groups}, key)


async def achievements(store: JsonStore, version: str | None, lang: str) -> Achievements:
    manifest = await versions_for(store)
    build = manifest.resolve(version)
    locale = language(lang, manifest)
    key = f"hsr/{build}/{locale}/achievement/achievement.json"
    result = await store.get(key, lambda raw: parse_achievements(raw, build, locale))
    assert result is not None
    return result
