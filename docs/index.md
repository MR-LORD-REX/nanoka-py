# nanoka-py

Use Nanoka's game database from Python 3.11+ with async clients and Pydantic v2.
The first supported game is **Honkai: Star Rail**. The same client can look up one
entry, prepare a local database, or compare changes between published builds.

```sh
pip install nanoka-py
```

```python
import asyncio
from nanoka import Nanoka


async def main() -> None:
    async with Nanoka.HSR() as hsr:
        character = await hsr.fetch_character_details(1514)
        print(character.name, character.version)
        print(character.art)


asyncio.run(main())
```

A lookup downloads missing JSON on demand. Image fields are URLs that a separate
application can use. No renderer or image downloader runs inside the library.

| I want to… | Read |
| --- | --- |
| Install the library and choose a client | [Getting started](guides/getting-started.md) |
| Download the current live and beta data | [Builds and caching](guides/cache.md) |
| Find an item by name or inspect a skill | [Details and achievements](hsr/details.md) |
| Show the wording and numbers that changed | [Comparing versions](hsr/comparisons.md) |
| Resolve active and upcoming seasons | [Endgame seasons](hsr/endgame.md) |
| Diagnose missing data or failed requests | [Errors and logging](guides/errors.md) |
| Check method signatures | [Client reference](reference/clients.md) |

Data comes from [Nanoka](https://hsr.nanoka.cc/) and its
[public manifest](https://static.nanoka.cc/manifest.json).
Availability changes with new builds. This is an independent client.
