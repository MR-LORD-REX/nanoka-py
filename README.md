# nanoka-py

An async Python library for [Nanoka](https://hsr.nanoka.cc/) game data, starting with **Honkai: Star Rail**.
Fetch localized Pydantic models, compare builds, and inspect endgame schedules.
The library caches JSON in `.nanoka_cache/` and returns image URLs. It never fetches image files.

## Installation

Install from PyPI with Python 3.11 or newer.

```sh
pip install nanoka-py
```

## Quick start

```python
import asyncio
from nanoka import Nanoka, RamCache


async def main() -> None:
    async with Nanoka.HSR(ram_cache=RamCache()) as hsr:
        character = await hsr.fetch_character_details(1514)
        print(character.version, character.name, character.art)

        kit = await hsr.fetch_character_details(1514, section="skills")
        print(kit.skills["151401"].description_at(6))

        diff = await hsr.fetch_character_details(1514, ("live", "beta"))
        for edit in diff.changes[:5]:
            print(edit.path, edit.before, edit.after)

        hall = await hsr.list_forgottenhall()
        if hall.live:
            season = await hsr.fetch_forgottenhall(hall.live[0])
            print(season.name, len(season.stages))


asyncio.run(main())
```

The first lookup downloads the manifest and just the documents it needs.
Use `await hsr.update_assets()` for the current live and highest beta builds in English.
Use `await hsr.update_assets("live", "ja")` for a single build and language.
`await hsr.update_assets(all=True)` downloads every published build in every language.

Use `"v1"` through `"v5"` for numbered betas of the live release. With `4.8` live,
`await hsr.fetch_character_details(1514, ("v1", "v2"))` compares `4.8.51` and
`4.8.52`. If either build is unavailable, `VersionError` lists the current beta
IDs, including intermediate builds such as `4.8.51+17772778`.

Character lookups accept `section="general"` or a structured field such as
`"skills"` or `"ranks"` for small typed responses. Comparisons support the same
selector. Endgame lookups can select a displayed `stage` or an Odyssey
`difficulty`, while retaining season details and effects. Selectors narrow the
response and keep complete JSON documents in the cache.

- [Getting started](docs/guides/getting-started.md) covers `Nanoka().hsr`, `HSRClient`, and closing clients.
- [Cache and versions](docs/guides/cache.md) covers offline reads, updates, and shared RAM.
- [Star Rail](docs/hsr/details.md) covers characters, equipment, items, monsters, and achievements.
- [Comparisons](docs/hsr/comparisons.md) explains inline changes and additions.
- [Endgame](docs/hsr/endgame.md) covers all five modes.
- [Development](docs/development/index.md) covers tests and serving the docs.

This project is an independent client. Game data and artwork belong to their respective owners.
Data is supplied by [Nanoka](https://hsr.nanoka.cc/).
