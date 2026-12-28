# Details and achievements

The five detail lookups have the same signature.
`identifier` accepts a positive integer, a numeric string, or an exact name.
`versions` accepts one build, two builds as a tuple, or `None` for the highest beta.
`lang` overrides the client's language for this call.

| Method | Example identifier | Single result |
| --- | --- | --- |
| `fetch_character_details` | `1514`, `"Ellen"` | `CharacterDetail` |
| `fetch_lightcone_details` | `20000`, `"Arrows"` | `LightConeDetail` |
| `fetch_item_details` | `1`, `"Stellar Jade"` | `ItemDetail` |
| `fetch_relicset_details` | `101`, `"Passerby of Wandering Cloud"` | `RelicSetDetail` |
| `fetch_monster_details` | `1002011` | `MonsterDetail` |

Exact name matching ignores capitalization, differences in spacing, and ruby
pronunciation markup. Multilingual catalogs are searched in the requested
language first, then in other published translations. Item names are taken
from the chosen localized item file. Duplicate names raise `AmbiguousNameError`
with a list of IDs, which is useful for characters with multiple Paths.

## Inspect a skill

```python
from nanoka import HSRClient
from nanoka.games.hsr import plain_text


async def character_details(hsr: HSRClient) -> None:
    character = await hsr.fetch_character_details(1514, versions="live", lang="en")
    print(character.name, character.path, character.element, character.stars)
    print(character.icon, character.round_icon, character.art)
    skill = character.skills["151401"]
    print(skill.name, skill.icon, skill.description_at(6))
    for rank in character.eidolons:
        print(rank.name, rank.description)
    if character.desc:
        print(plain_text(character.desc))
```

Descriptions in `desc` retain game markup. Call `plain_text` to remove style tags
and ruby readings. Use `description_at(level)` to expand skill or superimposition
parameters, or `format_description(text, params)` for an arbitrary effect.
An unavailable skill level returns `None`. Unsupported placeholders are preserved.
Skill icons are URLs when Nanoka links an icon to the skill or its type.
Exploration attacks and innate traces without a linked icon return `None`.

## Equipment, items, and monsters

```python
from nanoka import HSRClient


async def inspect(hsr: HSRClient) -> None:
    cone = await hsr.fetch_lightcone_details("Arrows")
    if cone.refinements:
        print(cone.refinements.description_at(1))

    relic = await hsr.fetch_relicset_details(101)
    for effect in relic.effects:
        print(effect.pieces, effect.description)

    item = await hsr.fetch_item_details(1, lang="ja")
    print(item.name, item.icon, item.item_comefrom)

    enemy = await hsr.fetch_monster_details(1002011)
    print(enemy.weaknesses, [variant.id for variant in enemy.variants])
```

You can pass a monster ID directly from an endgame wave. For example,
`await hsr.fetch_monster_details(100201101)` resolves the parent monster
`1002011`. Use `enemy.variant(100201101)` to inspect that encounter's
stat modifiers, resistances and skills. The snapshot keeps the parent ID.

IDs used as JSON object keys, including skill levels and relic parts, stay strings.
The numeric `id` fields on snapshots are integers. Pydantic's `model_dump(mode="json")`
and `model_dump_json()` include display URLs and computed fields.
Use `round_trip=True` when saving a model to validate it again later.

## Achievements

`fetch_achievements(version=None)` takes one build and uses the client's language.
Each series contains its own typed achievements.

```python
from nanoka import HSRClient


async def achievements(hsr: HSRClient) -> None:
    groups = await hsr.fetch_achievements()
    print(groups.version, groups.count)
    for series in groups.series:
        print(series.name, len(series.achievements))
```

See the [detail model reference](../reference/hsr/details.md) for nested types.
