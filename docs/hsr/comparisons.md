# Comparing versions

Pass a two-string tuple in the same order as Nanoka's **Before** and **After**
selectors. A single build returns a regular detail model. All five
[detail methods](details.md) support comparisons.

```python
from nanoka import HSRClient


async def compare(hsr: HSRClient) -> None:
    result = await hsr.fetch_character_details(1514, ("live", "beta"))
    print(result.versions)
    for section, changes in result.sections.items():
        print(section, len(changes))
    for edit in result.changes:
        print(edit.kind, edit.path)
        for span in edit.spans:
            print(span.kind, repr(span.text))
```

By default, snapshots are complete typed models, including unchanged fields. If a
name changed, a match on either side selects the same numeric ID in both builds.
When that ID exists in only one catalog, the missing side is `None` and the
whole-entry edit has an empty path. Missing detail files for a listed ID raise
`NotFoundError` so a failed download cannot masquerade as a removed character.

| Field | Meaning |
| --- | --- |
| `versions` | Resolved pair of exact build strings |
| `before`, `after` | Typed localized snapshots in the caller's order |
| `changes` | Field additions, removals, and value changes |
| `sections` | Edits grouped by top-level field |
| `change.path` | JSON Pointer, e.g. `/skills/151408/desc` |
| `change.before`, `change.after` | JSON values on each side |
| `change.spans` | Ordered text runs marked `unchanged`, `removed`, or `added` |

The comparison omits the snapshot's build and language metadata and derived
Pydantic computed fields. Lists are compared by position. Raw text spans preserve
the original markup and whitespace, so dropping added runs recovers the old text
and dropping removed runs recovers the new text.

## Compare a character section

Use the same `section` selector as a single character lookup to narrow both
snapshots and their changes.

```python
from nanoka import HSRClient


async def compare_skills(hsr: HSRClient) -> None:
    diff = await hsr.fetch_character_details(1514, ("live", "beta"), section="skills")
    if diff.before is not None and diff.after is not None:
        print(diff.before.skills["151401"].description_at(6))
        print(diff.after.skills["151401"].description_at(6))
    for edit in diff.changes:
        print(edit.path, edit.before, edit.after)
```

This returns `Comparison[CharacterSkills]`. Each side contains only `id`,
`version`, `lang`, and `skills`. Edits to lore, ranks or other sections are
excluded. `section="general"` compares scalar general fields. Missing characters
still produce a `None` snapshot and a whole-entry addition or removal containing
only the selected data. Omit `section` to compare the complete character.

## Display changes at a chosen skill level

The [Nanoka comparison for Ellen](https://hsr.nanoka.cc/character/1514?from=4.7.54&to=4.8)
shows inline wording changes, voice credits, and combat descriptions.
The same pair can be queried while those builds are still published.

```python
from nanoka import HSRClient, compare_text


async def skill_changes(hsr: HSRClient) -> None:
    diff = await hsr.fetch_character_details(1514, ("4.7.54", "4.8"))
    if diff.before is None or diff.after is None:
        return
    old = diff.before.skills["151408"].description_at(6)
    new = diff.after.skills["151408"].description_at(6)
    for span in compare_text(old or "", new or ""):
        print(span.kind, repr(span.text))
```

For these builds, the faction changes from an empty field to “Another World”.
The skill description replaces “inflicting” with “inflicts”. Formatting both sides
before comparing them also reveals numeric changes when the template stays the
same. The library supplies structured text runs. Word boundaries may differ
from the website's styling.
