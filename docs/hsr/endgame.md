# Endgame seasons

Call a list method to discover numeric season IDs. Each returns an
`EndgameIDs` model retaining its `all`, `live`, and `upcoming` ID lists, plus
`entries: list[CatalogEntry]` with `.id: int` and `.name: str | None` on each entry.
Entries are sorted by ascending numeric ID. Fetch a season by passing an integer
from that mode's list or an entry's `.id`.

| Mode | List method | Search method | Detail method |
| --- | --- | --- | --- |
| Forgotten Hall and Memory of Chaos | `list_forgottenhall()` | `search_forgottenhall(query)` | `fetch_forgottenhall(id)` |
| Odyssey | `list_odyssey()` | `search_odyssey(query)` | `fetch_odyssey(id)` |
| Apocalyptic Shadow | `list_apocalyptic_shadow()` | `search_apocalyptic_shadow(query)` | `fetch_apocalyptic_shadow(id)` |
| Anomaly Arbitration | `list_anomaly()` | `search_anomaly(query)` | `fetch_anomaly(id)` |
| Pure Fiction | `list_purefiction()` | `search_purefiction(query)` | `fetch_purefiction(id)` |

Search methods take `query: str, version=None` and return `list[CatalogEntry]`
sorted by ascending numeric ID. Entry names and season details use the client's
language; entry names are plain text with English, then another available
translation as fallbacks, or `None` if unnamed. There is no per-call language
parameter.

Search matches a substring of the displayed name using the same rules as
[catalog search](details.md#browse-and-search-catalogs): remove markup with
`plain_text`, apply Unicode NFKC normalization and `casefold()`, and trim and
collapse whitespace in both query and name. No matches returns `[]`; unnamed
entries do not match. A nonstring query or one that becomes blank after
normalization raises `InvalidArgumentError` before any I/O.

All methods accept a single `version` build or
[version alias](../guides/cache.md#choose-a-build), including `"live"`, `"beta"`,
`"latest"`, and `"v1"` through `"v5"`. The default `version=None` selects the
highest beta. Comparison tuples raise `VersionError`.

```python
from nanoka import HSRClient


async def seasons(hsr: HSRClient) -> None:
    hall = await hsr.list_forgottenhall()
    for entry in hall.entries:
        print(entry.id, entry.name)

    for entry in await hsr.search_forgottenhall("memory", version="live"):
        print(entry.id, entry.name)

    for season_id in hall.live:
        season = await hsr.fetch_forgottenhall(season_id)
        print(season.name, season.schedule.live_end)
        for stage in season.stages:
            print(stage.id, stage.monster_ids)

    odyssey = await hsr.list_odyssey()
    if odyssey.all:
        voyage = await hsr.fetch_odyssey(odyssey.all[-1])
        print(voyage.ban_path, voyage.trial_avatar)
        for difficulty in voyage.difficulty:
            print(difficulty.name, difficulty.avatar_count, len(difficulty.level))
```

## Select a stage or difficulty

The fetch methods accept optional keyword-only selectors. Leaving a selector
as `None` returns the complete season.

| Method | Selector | Allowed values |
| --- | --- | --- |
| `fetch_forgottenhall` | `stage` | Integers 1–12 |
| `fetch_apocalyptic_shadow` | `stage` | Integers 1–4 |
| `fetch_purefiction` | `stage` | Integers 1–4 |
| `fetch_odyssey` | `difficulty` | `"easy"`, `"normal"`, `"hard"`, `"sojourner"` |

```python
from nanoka import HSRClient


async def selected_seasons(hsr: HSRClient) -> None:
    hall = await hsr.fetch_forgottenhall(1037, stage=12)
    shadow = await hsr.fetch_apocalyptic_shadow(3023, stage=4)
    fiction = await hsr.fetch_purefiction(2028, stage=4)
    voyage = await hsr.fetch_odyssey(4001, difficulty="sojourner")

    print(hall.stages, shadow.buff_list1)
    print(fiction.buff, fiction.option, fiction.sub_option)
    print(voyage.difficulty[0].name, voyage.reward)
```

`stage` selects the displayed floor number using the order of main stages in
the document. It includes both battle halves and every linked continuation
record, preserving their published order. Internal IDs differ from displayed
floor numbers. For example, floor 12 can contain records `5612` and `5613`.
Season metadata, schedules and effects are retained, including all Pure Fiction
buffs, options and sub-options. Historical Hall seasons with more than 12 floors
still return every floor when `stage` is omitted.

Odyssey retains common season data, restrictions, fortunes, benedictions and
rewards, with exactly the selected entry in `.difficulty`. Selectors use stable
IDs 1–4 for easy, normal, hard and sojourner, independently of localized labels.
The allowed names are also exported as the `OdysseyDifficultyName` literal type
from `nanoka.games.hsr.models`. Anomaly has no additional selector.

Invalid selector values, including booleans and out-of-range stage numbers,
raise `InvalidArgumentError` before downloading anything. A valid stage or
difficulty missing from the selected season raises `NotFoundError`. Filters
narrow returned models while the complete JSON remains in the disk and RAM
caches for future lookups.

## Calendar rules

- Times without offsets are treated as UTC, matching the HSR reference client.
  An official window includes `live_begin` and excludes `live_end`. A future
  official start places the season in `upcoming`.
- Test dates in `begin` and `end` are preserved on the schedule. They never
  promote a beta event to live status.
- If a beta omits official dates, the client checks the live catalog for a
  published window. An undated season found only in a newer beta is upcoming.
- When no official window is active, the highest undated Anomaly Arbitration
  ID in the live build is the inferred live season. Earlier undated seasons
  and permanent floors stay in `all`.
- An absent optional mode catalog (Odyssey or Pure Fiction) yields empty ID lists
  and `entries=[]`; its search returns `[]`. Fetching an unavailable ID raises
  `NotFoundError`.

Odyssey data for version 5.0 first appears in beta catalogs such as
[4.8.51](https://static.nanoka.cc/hsr/4.8.51/maze_odyssey.json).
The detail includes difficulties, journey nodes, character restrictions, fortunes,
benedictions and rewards.

!!! warning "Pure Fiction deprecation"
    Pure Fiction is scheduled for removal in game version 5.0. Its list, search,
    and fetch methods emit `PureFictionWarning`, a `DeprecationWarning` subclass.
    Select an older available build to inspect historical seasons.

See the [endgame types](../reference/hsr/endgame.md) for the floor and wave structures.
