"""Bounded JSON synchronization for Honkai: Star Rail."""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable, Iterable
from functools import partial

from ..._logging import logger
from ..._store import Document, JsonStore, Refresh
from ...errors import InvalidArgumentError
from ...models import UpdateReport
from ._catalogs import MODES, check_catalog
from ._endgame import parse_calendar, parse_season
from ._entities import ENTITIES, check_items, parse_achievements, parse_detail
from ._manifest import language, parse_manifest


async def _run_jobs(
    paths: Iterable[str], worker: Callable[[str], Awaitable[None]], concurrency: int
) -> None:
    # A fixed worker pool avoids allocating one task per detail document.
    pending = iter(paths)

    async def run() -> None:
        for path in pending:
            await worker(path)

    tasks = [asyncio.create_task(run()) for _ in range(concurrency)]
    try:
        await asyncio.gather(*tasks)
    finally:
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)


async def _sync_build(store: JsonStore, version: str, report: UpdateReport) -> None:
    prefix = f"hsr/{version}/"
    index_key = prefix + "index.json"
    refresh = Refresh(await store.read_index(index_key), report)
    entities = {spec.kind: spec for spec in ENTITIES}
    modes = {mode.catalog: mode for mode in MODES}
    details: dict[str, Callable[[str, Document], object]] = {}

    async def discover(name: str) -> None:
        path = f"{prefix}{name}.json"
        if name in entities:
            entries = await store.get(path, check_catalog, refresh=refresh)
            for key, row in (entries or {}).items():
                details[f"{name}/{key}.json"] = partial(
                    parse_detail, entities[name], version, int(key), row
                )
        else:
            mode = modes[name]
            calendar = await store.get(
                path, parse_calendar, optional=mode.optional, refresh=refresh
            )
            for key, schedule in (calendar or {}).items():
                details[f"{mode.folder}/{key}.json"] = partial(
                    parse_season, mode, schedule, version
                )

    async def auxiliary(path: str) -> None:
        await store.get(prefix + path, lambda raw: raw, optional=True, refresh=refresh)

    pool = store.http.concurrency
    await _run_jobs([*entities, *modes], discover, pool)
    await _run_jobs(
        ["monstervalue.json", "EliteGroup.json", "HardLevelGroup.json", "InfiniteEliteGroup.json"],
        auxiliary,
        pool,
    )
    for lang in report.languages:
        locale = f"{prefix}{lang}/"
        logger.info("Updating HSR %s (%s)", version, lang)
        for catalog_path in ("item.json", "item_all.json"):
            await store.get(
                locale + catalog_path,
                check_catalog,
                optional=catalog_path == "item_all.json",
                refresh=refresh,
                check_download=partial(check_items, version, lang),
            )
        await store.get(
            locale + "achievement/achievement.json",
            partial(parse_achievements, build=version, locale=lang),
            refresh=refresh,
        )
        await _run_jobs(
            [
                f"{lang}/currency/{kind}.json"
                for kind in ("item", "role", "trait", "buff", "augment")
            ]
            + [f"diff/{lang}.json", f"{lang}/maze/version.json", f"{lang}/peak/version.json"],
            auxiliary,
            pool,
        )

        async def detail(path: str, base: str = locale, language: str = lang) -> None:
            await store.get(
                base + path,
                partial(details[path], language),
                optional=True,
                refresh=refresh,
            )

        await _run_jobs(sorted(details), detail, pool)
        await store.save(index_key, refresh.index)


async def update(
    store: JsonStore, version: str | None, lang: str | None, *, all: bool
) -> UpdateReport:
    if type(all) is not bool:
        raise InvalidArgumentError("all must be a boolean.")
    if all and (version is not None or lang is not None):
        raise InvalidArgumentError("Use all=True alone or select a version and language.")
    async with store.update_lock:
        document: Document = await store.download("manifest.json")
        versions = parse_manifest(document)
        if all:
            builds, locales = versions.available, versions.languages
        else:
            builds = (
                list(dict.fromkeys((versions.live, versions.beta)))
                if version is None
                else [versions.resolve(version)]
            )
            locales = [language("en" if lang is None else lang, versions)]
        report = UpdateReport(
            versions=builds, languages=locales, live=versions.live, beta=versions.beta
        )
        for build in builds:
            await _sync_build(store, build, report)
        # Do not move the default version forward while downloads are incomplete.
        await store.save("manifest.json", document)
        report.missing.sort()
        logger.info(
            "HSR update finished with %d downloaded, %d unchanged and %d unavailable",
            report.downloaded,
            report.unchanged,
            len(report.missing),
        )
        return report
