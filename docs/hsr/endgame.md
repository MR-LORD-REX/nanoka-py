# Endgame seasons

Call a list method to discover numeric season IDs. Each returns an
`EndgameIDs` model with `all`, `live`, and `upcoming` lists. Fetch a season
by passing an integer from that mode's list. Both methods accept a single
`version` or default to the highest beta. Season details use the client's
language. There is no per-call language parameter.

| Mode | List method | Detail method |
| --- | --- | --- |
| Forgotten Hall and Memory of Chaos | `list_forgottenhall()` | `fetch_forgottenhall(id)` |
| Odyssey | `list_odyssey()` | `fetch_odyssey(id)` |
| Apocalyptic Shadow | `list_apocalyptic_shadow()` | `fetch_apocalyptic_shadow(id)` |
| Anomaly Arbitration | `list_anomaly()` | `fetch_anomaly(id)` |
| Pure Fiction | `list_purefiction()` | `fetch_purefiction(id)` |

```python
from nanoka import HSRClient


async def seasons(hsr: HSRClient) -> None:
    hall = await hsr.list_forgottenhall()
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
- An absent Odyssey or Pure Fiction catalog yields empty lists. Fetching an
  unavailable ID raises `NotFoundError`.

Odyssey data for version 5.0 first appears in beta catalogs such as
[4.8.51](https://static.nanoka.cc/hsr/4.8.51/maze_odyssey.json).
The detail includes difficulties, journey nodes, character restrictions, fortunes,
benedictions and rewards.

!!! warning "Pure Fiction deprecation"
    Pure Fiction is scheduled for removal in game version 5.0. Both list and
    fetch methods emit `PureFictionWarning`, a `DeprecationWarning` subclass.
    Select an older available build to inspect historical seasons.

See the [endgame types](../reference/hsr/endgame.md) for the floor and wave structures.
