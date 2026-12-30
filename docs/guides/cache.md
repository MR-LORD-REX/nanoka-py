# Builds and caching

## Choose a build

`await hsr.get_versions()` returns the HSR entry from the root `manifest.json`.
It exposes `live`, `latest`, `beta`, `available`, and `languages`.
The first online lookup saves the manifest. Later lookups use that file until
you call `update_assets()`. This keeps consecutive calls on the same published builds.

| Selector | Meaning |
| --- | --- |
| `None` or `"beta"` | Highest published build, comparing numeric components |
| `"live"` | Current public release named by the manifest |
| `"latest"` | Provider's latest entry, falling back to the highest build |
| `"v1"` through `"v5"` | Numbered betas of the live release, from `.51` through `.55` |
| `"4.8.51+17772778"` | Exact build, if present in the current manifest |
| `("live", "beta")` | Two snapshots for [detail comparisons](../hsr/comparisons.md) |

### Numbered betas

With `4.8` live, `"v1"` selects `4.8.51`, `"v2"` selects `4.8.52`, and so on
through `"v5"` for `4.8.55`. The same aliases work in lookups, comparisons,
and `update_assets()`. To check availability without fetching character data,
call `(await hsr.get_versions()).resolve("v2")`.

Each alias requires the exact base build. An intermediate revision displayed
as `4.8.51 (17772778)` has its own data and leaves the numbering unchanged.
Pass its full ID to select it, for example
`await hsr.fetch_character_details(1514, "4.8.51+17772778")`.

If the manifest only goes up to `4.8.52`, requesting `"v5"` raises
`VersionError` with a list of IDs you can use instead.

```text
'v5' (4.8.55) is unavailable. Current beta versions: 4.8.51, 4.8.51+17772778, 4.8.52.
```

The list reflects the manifest used for the request. If a new beta has appeared
since your last lookup, `await hsr.update_assets("v2")` checks the latest manifest
and downloads that build if available. A build retired from the manifest raises
`VersionError` once the cache is refreshed.

## Update JSON

```python
from nanoka import Nanoka


async def sync() -> None:
    async with Nanoka.HSR() as hsr:
        report = await hsr.update_assets()
        print(report.versions, report.languages)
        print(report.downloaded, report.unchanged, report.missing)
```

| Call | Selected data |
| --- | --- |
| `update_assets()` | Live and highest beta in English, deduplicated when equal |
| `update_assets("live", "ja")` | Live in Japanese |
| `update_assets(version="beta")` | Highest beta in English |
| `update_assets(lang="ko")` | Live and highest beta in Korean |
| `update_assets(all=True)` | Every published build in every supported language |

Updates default to English even for a client configured with another language.
For localized details the client accepts `en`, `zh`, `ja`, and `ko`, plus common aliases
including `en-US`, `zh-CN`, `jp`, and `kr`. If the manifest supplies a language list,
it determines the available folders.

!!! warning "Full database size"
    A single build can contain over a thousand JSON documents per language.
    Use `all=True` on its own when you need the whole database. For a small number
    of entries, the ordinary fetch methods download just the missing documents.

The updater downloads each shared catalog once per version, then discovers detail
IDs from those catalogs. This includes seasons missing from older version maps.
Conditional requests use ETags when available. A missing optional file, such as
Odyssey on a build before its introduction, is listed in `report.missing`.
HTTP failures and invalid JSON raise [specific exceptions](errors.md).
Each file is replaced atomically. The root manifest is published after all selected
downloads finish. If an update stops early, individual files already written remain
available. There is no transaction spanning the entire directory.

## Disk layout

By default the cache is created in the working directory on the first write.
Set `cache_dir` to choose a persistent location for a server.

```text
.nanoka_cache/
├── manifest.json
└── hsr/
    └── <version>/
        ├── index.json
        ├── character.json
        ├── maze_odyssey.json
        └── en/
            ├── character/1514.json
            ├── achievement/achievement.json
            └── odyssey/4001.json
```

`index.json` stores ETags and tracks optional documents that returned HTTP 404.
An update checks those documents again. The version folder mirrors Nanoka's
JSON paths. Image URLs in returned models are never fetched or stored as images.

## Offline and RAM access

```python
from nanoka import HSRClient, RamCache


async def example() -> None:
    memory = RamCache(max_entries=64)
    async with HSRClient(ram_cache=memory) as online:
        await online.fetch_character_details(1514)

    async with HSRClient(offline=True, ram_cache=memory) as offline:
        print((await offline.fetch_character_details(1514)).name)
    print(len(memory))
    memory.clear()
```

Without a `RamCache`, each call reads the required JSON from disk.
The optional cache keeps decoded documents in least-recently-used order.
Its default capacity is 128 files. Pass `max_entries=None` for an unbounded cache.
Updated files invalidate earlier entries. Closing a client leaves the caller's
cache available, and clearing RAM leaves files on disk.

Offline clients never open a network session. Missing required files raise
`CacheMissError`. An optional catalog confirmed absent on the server returns
an empty calendar. For complete offline schedules, sync both live and beta first.
