# Getting started

## Install from a checkout

Run this command in the directory containing `pyproject.toml` with Python 3.11 or newer.

```sh
python -m pip install .
```

The project name is `nanoka-py`. Python imports use `nanoka`.

## One game

Use `async with` to release the HTTP session automatically, including when a lookup fails.

```python
import asyncio
from nanoka import Nanoka


async def main() -> None:
    async with Nanoka.HSR() as hsr:
        builds = await hsr.get_versions()
        print(builds.live, builds.beta)
        character = await hsr.fetch_character_details("Ellen", versions="live")
        print(character.name, character.path, character.element)


asyncio.run(main())
```

## Main client

`Nanoka` owns the game clients and closes them together.
A client-level language also applies to achievements and endgame details.

```python
from nanoka import Nanoka, RamCache


async def lookup() -> None:
    cache = RamCache(max_entries=256)
    async with Nanoka(lang="ja", ram_cache=cache) as client:
        print((await client.hsr.fetch_item_details(1)).name)
        print((await client.hsr.fetch_item_details(1, lang="en")).name)
```

## Long-lived clients

For a service, keep a single `HSRClient` on one running event loop.
`Nanoka.HSR` and `HonkaiStarRailClient` refer to that class.
Construction starts no network requests. Close the instance on shutdown.

```python
from nanoka import HSRClient


async def lookup() -> None:
    hsr = HSRClient(cache_dir="./game-data")
    try:
        item = await hsr.fetch_item_details("Stellar Jade")
        print(item.icon)
    finally:
        await hsr.close()
```

Closing twice is safe. A closed instance raises `ClientClosedError` on further lookups.
Create a fresh client to reuse the same [disk or RAM cache](cache.md).
