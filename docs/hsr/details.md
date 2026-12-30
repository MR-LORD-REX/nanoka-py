# Details and achievements

The five detail lookups share identifier, version and language arguments.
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

## Browse and search catalogs

List methods take `version=None`; search methods take `query: str, version=None`.
Both return `list[CatalogEntry]`, sorted by ascending numeric ID. Each entry has
`.id: int` and `.name: str | None`.

| Catalog | List method | Search method |
| --- | --- | --- |
| Characters | `list_characters` | `search_characters` |
| Items | `list_items` | `search_items` |
| Light cones | `list_lightcones` | `search_lightcones` |
| Relic sets | `list_relicsets` | `search_relicsets` |
| Monsters | `list_monsters` | `search_monsters` |

Names are plain text in the client's language, falling back to English, then
another available translation. An unpublished name is `None`.
Search matches a substring of the displayed name. Both query and name have
markup removed with `plain_text`, Unicode NFKC normalization and `casefold()`
applied, and whitespace trimmed and collapsed. No matches returns `[]`;
unnamed entries do not match. A nonstring query or one that becomes blank after
normalization raises `InvalidArgumentError` before any I/O.

Lists and searches accept the same single build or
[version alias](../guides/cache.md#choose-a-build): `"live"`, `"beta"`, `"latest"`,
or `"v1"` through `"v5"`. `None` selects the highest beta. Comparison tuples
raise `VersionError`.

```python
from nanoka import HSRClient


async def browse(hsr: HSRClient) -> None:
    for entry in await hsr.list_characters(version="live"):
        print(entry.id, entry.name)

    for entry in await hsr.search_items("jade", version="live"):
        print(entry.id, entry.name)
```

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

## Select a character section

Pass the keyword-only `section` argument to return a small typed Pydantic model.
Omit it, or use `section=None`, for the complete `CharacterDetail`.

```python
from nanoka import HSRClient


async def selected_details(hsr: HSRClient) -> None:
    kit = await hsr.fetch_character_details(1514, section="skills")
    print(kit.id, kit.version, kit.lang)
    print(kit.skills["151401"].description_at(6))

    general = await hsr.fetch_character_details(1514, section="general")
    print(general.name, general.path, general.element, general.art)
```

Every structured section response contains `id`, `version`, `lang`, and the
selected field. For example, `CharacterSkills` exposes typed `.skills` and its
serialized output omits ranks, stats and other sections. Linked skill icons and
eidolon art remain available. Empty or unpublished sections return their typed
empty value, such as `{}`, `[]`, or `None`.

| Section | Result model | Selected data |
| --- | --- | --- |
| `general` | `CharacterGeneral` | Scalar fields, Path, element, stars and image URLs |
| `chara_info` | `CharacterCharaInfo` | Faction, voices and stories |
| `skills` | `CharacterSkills` | Combat skills |
| `ranks` | `CharacterRanks` | Regular eidolons |
| `skill_trees` | `CharacterSkillTrees` | Trace levels, bonuses and materials |
| `ex_ranks` | `CharacterExRanks` | Additional unlock ranks |
| `enhanced` | `CharacterEnhanced` | Enhanced kits |
| `memosprite` | `CharacterMemosprite` | Summoned companion, or `None` |
| `unique` | `CharacterUnique` | Referenced skills and effects |
| `stats` | `CharacterStats` | Base stats and ascension costs |
| `relics` | `CharacterRelics` | Recommended relic build, or `None` |
| `lightcones` | `CharacterLightcones` | Recommended light cone IDs |
| `teams` | `CharacterTeams` | Team suggestions |
| `skin` | `CharacterSkin` | Published skin details |

Import these models and the `CharacterSection` literal type from
`nanoka.games.hsr.models`. General responses retain metadata and scalar fields
such as name and description, plus computed display fields. They omit nested
objects and lists. Unknown section selectors raise `InvalidArgumentError`.

Sections narrow the returned data. The client still downloads and caches the
complete JSON document, so later lookups can select another section or the full
character. A two-version lookup returns the same selected type on both sides
with changes limited to that selection. See [comparisons](comparisons.md).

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
