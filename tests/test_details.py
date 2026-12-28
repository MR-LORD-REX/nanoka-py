import asyncio
from collections import Counter

import pytest
from conftest import BETA, LIVE
from pydantic import BaseModel

from nanoka import (
    AmbiguousNameError,
    CacheMissError,
    ClientClosedError,
    Comparison,
    DataError,
    HSRClient,
    InvalidArgumentError,
    LanguageError,
    Nanoka,
    NotFoundError,
    RamCache,
    VersionError,
    compare_text,
)
from nanoka.games.hsr import format_description, plain_text
from nanoka.games.hsr.models import (
    Achievement,
    Achievements,
    CharacterDetail,
    CharacterSkill,
    ItemDetail,
    LightConeDetail,
    MonsterDetail,
    RelicSetDetail,
)


@pytest.mark.parametrize(
    ("kind", "entry_id", "name", "model", "path"),
    [
        ("character", 1514, "  ELLEN ", CharacterDetail, "/skills/151401/level/6/param_list/0"),
        ("lightcone", 20000, " arrows ", LightConeDetail, "/refinements/level/1/param_list/0"),
        ("relicset", 134, "The   Heretic", RelicSetDetail, "/parts/31341/story"),
        ("item", 1, "sTEllar jade", ItemDetail, "/item_desc"),
        ("monster", 90, "ICY Lance", MonsterDetail, "/hp_base"),
    ],
)
async def test_all_detail_methods(cdn, kind, entry_id, name, model, path):
    async with cdn.client() as c:
        method = getattr(c, f"fetch_{kind}_details")
        first = await method(entry_id)
        assert isinstance(first, model) and isinstance(first, BaseModel)
        assert first.version == BETA and first.lang == "en"
        assert first == await method(str(entry_id)) == await method(name)
        assert first.icon.startswith("https://static.nanoka.cc/assets/hsr/")
        assert first.icon.endswith(".webp")
        old = await method(name, versions=LIVE, lang="en")
        assert old.version == LIVE
        pair = await method(name, ("live", "beta"))
        assert isinstance(pair, Comparison[model])
        assert pair.versions == (LIVE, BETA)
        assert pair.before == old and pair.after == first
        assert path in {change.path for change in pair.changes}
        assert all(change.path not in ("/version", "/lang") for change in pair.changes)
        assert type(pair).model_validate_json(pair.model_dump_json(round_trip=True)) == pair
        assert (await method(entry_id, (BETA, LIVE))).before == first
        assert not (await method(name, (BETA, BETA))).changes
        assert all(n == 1 for n in cdn.calls.values())
        assert all(path.endswith(".json") for path in cdn.calls)
        assert "SpriteOutput/" not in pair.model_dump_json()


async def test_inline_changes_names_and_rendered_descriptions(cdn):
    async with cdn.client() as c:
        comparison = await c.fetch_character_details("Ellen", (LIVE, BETA))
        assert comparison.before and comparison.after
        assert comparison.before.name == comparison.after.name == "Ellen"
        assert comparison.before.skills["151401"].description_at(6) == "Deals 100%."
        assert comparison.after.skills["151401"].description_at(6) == "Deals 120%."
        assert comparison.after.skills["151401"].description_at(999) is None
        assert comparison.after.skills["151401"].max_level == 6
        assert isinstance(comparison.after.skills["151401"], CharacterSkill)
        assert comparison.after.skills["151401"].icon.endswith("/SkillIcon_1514_Normal.webp")
        assert comparison.after.ranks["1"].bg_image_path.endswith("/1514/1514_Rank_1.webp")
        assert comparison.after.stats["0"].hp_base == 103
        assert comparison.after.path == "destruction"
        assert comparison.after.element == "ice"
        assert comparison.after.stars == 5
        assert comparison.after.eidolons[0].id == 151401
        assert comparison.after.model_extra["future/mechanic~"]["points"] == [0, 1]
        assert comparison.sections["chara_info"][0].spans[0].text == "Another World"
        assert comparison.sections["chara_info"][0].spans[0].kind == "added"
        assert comparison.sections["desc"][0].before == "At the start"
        change = next(e for e in comparison.changes if e.path == "/future~1mechanic~0/points/1")
        assert change.kind == "added" and change.after == 1
        back = await c.fetch_character_details("Ellen", (BETA, LIVE))
        assert any(e.kind == "removed" for e in back.changes)


async def test_typed_substructures_and_image_urls(cdn):
    async with cdn.client() as c:
        cone = await c.fetch_lightcone_details(20000)
        assert cone.refinements.description_at(1) == "Gain 20%."
        assert cone.art.endswith("lightconemaxfigures/20000.webp")
        assert cone.stats[0].equipment_id == 20000
        item = await c.fetch_item_details(1)
        assert item.item_comefrom[0].desc == "Mission rewards"
        assert item.icon.endswith("itemfigures/900001.webp")
        relic = await c.fetch_relicset_details(134)
        assert relic.parts["31341"].icon.endswith("relicfigures/IconRelic_134_1.webp")
        assert relic.parts["31341"].slot == "head"
        assert relic.effects[0].description == "ATK 10%"
        assert relic.effects[0].pieces == 2
        monster = await c.fetch_monster_details(90)
        assert monster.weaknesses == ["fire"]
        assert monster.variants[0].skill_list[0].id == 1
        assert monster.image_path.endswith("monsterfigure/Monster_90.webp")
        assert monster.icon.endswith("monstermiddleicon/Monster_90.webp")


async def test_stage_variant_ids_resolve_to_parent_documents(cdn):
    async with cdn.client() as client:
        enemy = await client.fetch_monster_details("901")
        assert enemy.id == 90 and enemy.variant(901).skill_list[0].id == 1
        assert enemy.variant(999) is None
        pair = await client.fetch_monster_details(901, ("live", "beta"))
        assert pair.before.id == pair.after.id == 90
        assert pair.after == enemy
        assert not any(path.endswith("/monster/901.json") for path in cdn.calls)


async def test_locale_and_aliases(cdn):
    async with Nanoka(base_url=cdn.base_url, cache_dir=cdn.cache, lang="ja") as root:
        c = root.hsr
        assert isinstance(c, HSRClient)
        assert Nanoka.HSR is HSRClient
        assert (await c.fetch_character_details("Ellen")).name == "エレン"
        assert (await c.fetch_character_details("エレン", lang="cn")).name == "艾莲"
        assert (await c.fetch_character_details("  艾莲  ", lang="ko-kr")).name == "엘렌"
        assert (await c.fetch_lightcone_details("矢じり")).name == "矢じり"
        with pytest.raises(LanguageError):
            await c.fetch_character_details(1514, lang="bad")
    with pytest.raises(ClientClosedError):
        await c.fetch_item_details(1)
    await root.close()


async def test_achievement_grouping_and_single_version(cdn):
    async with cdn.client(lang="ja") as c:
        groups = await c.fetch_achievements()
        assert isinstance(groups, Achievements)
        assert groups.version == BETA and groups.count == 1
        assert groups.series[0].name == "ja"
        assert groups.series[0].id == 1
        assert isinstance(groups.series[0].achievements[0], Achievement)
        assert (await c.fetch_achievements(LIVE)).version == LIVE
        with pytest.raises(VersionError):
            await c.fetch_achievements((LIVE, BETA))
        with pytest.raises(TypeError):
            await c.fetch_achievements(lang="ja")


async def test_renames_and_missing_entries(cdn):
    cdn.documents[f"hsr/{LIVE}/character.json"]["1514"]["en"] = "Before name"
    cdn.documents[f"hsr/{LIVE}/en/character/1514.json"]["name"] = "Before name"
    async with cdn.client() as c:
        pair = await c.fetch_character_details("Before name", (LIVE, BETA))
        assert pair.before.name == "Before name" and pair.after.name == "Ellen"
        added = await c.fetch_character_details("New character", (LIVE, BETA))
        assert added.before is None and added.after.id == 1601
        assert len(added.changes) == 1
        assert added.changes[0].kind == "added" and added.changes[0].path == ""
        removed = await c.fetch_character_details(1601, (BETA, LIVE))
        assert removed.before.id == 1601 and removed.after is None
        assert removed.changes[0].kind == "removed"
        with pytest.raises(NotFoundError):
            await c.fetch_character_details("New character", LIVE)
        with pytest.raises(NotFoundError):
            await c.fetch_character_details(999, (BETA, LIVE))


async def test_ambiguous_name_and_mismatched_id(cdn):
    cdn.documents[f"hsr/{BETA}/character.json"]["1001"] = {"en": "Ellen"}
    cdn.documents[f"hsr/{BETA}/en/monster/90.json"]["id"] = 999
    async with cdn.client() as c:
        with pytest.raises(AmbiguousNameError) as caught:
            await c.fetch_character_details("ellen")
        assert caught.value.ids == [1001, 1514]
        assert (await c.fetch_character_details("1514")).id == 1514
        with pytest.raises(DataError, match="mismatch"):
            await c.fetch_monster_details(90)


@pytest.mark.parametrize(
    "selector", [("live",), ("live", None), ("live", "beta", "4.5"), [], "9.99", 1]
)
async def test_version_errors(cdn, selector):
    async with cdn.client() as c:
        with pytest.raises(VersionError):
            await c.fetch_character_details(1514, selector)
    assert set(cdn.calls) <= {"manifest.json"}


@pytest.mark.parametrize("identifier", ["", " ", 0, -1, True, 1.0, None, []])
async def test_identifier_errors(cdn, identifier):
    async with cdn.client() as c:
        with pytest.raises(InvalidArgumentError):
            await c.fetch_item_details(identifier)
    assert not cdn.calls


async def test_item_summary_fallback(cdn):
    del cdn.documents[f"hsr/{BETA}/en/item_all.json"]
    cdn.documents[f"hsr/{BETA}/en/item.json"] = {
        "1": {"ItemName": "Jade", "ItemIconPath": "SpriteOutput/ItemIcon/900001.png"}
    }
    async with cdn.client() as c:
        assert (await c.fetch_item_details("Jade")).icon.endswith("900001.webp")


async def test_on_demand_concurrency_and_manual_close(cdn):
    cdn.delay = 0.01
    client = cdn.client()
    try:
        items = await asyncio.gather(*(client.fetch_character_details(1514) for _ in range(12)))
        assert len(items) == 12 and all(d.name == "Ellen" for d in items)
        assert cdn.calls == Counter(
            {
                "manifest.json": 1,
                f"hsr/{BETA}/character.json": 1,
                f"hsr/{BETA}/en/character/1514.json": 1,
            }
        )
    finally:
        await client.close()
    await client.close()
    with pytest.raises(ClientClosedError):
        await client.get_versions()


async def test_external_ram_cache_reuses_json_and_isolates_results(cdn, monkeypatch):
    from nanoka import _store

    count = 0
    original = _store._decode

    def counted(*args):
        nonlocal count
        count += 1
        return original(*args)

    monkeypatch.setattr(_store, "_decode", counted)
    ram = RamCache(4)
    async with cdn.client(ram_cache=ram) as c:
        d = await c.fetch_character_details("ellen")
        assert len(ram) == count == 3
        d.name = "changed"
        d.skills["151401"].level["6"].param_list[0] = 555
    async with cdn.client(ram_cache=ram, offline=True) as offline:
        d = await offline.fetch_character_details(1514)
        assert d.name == "Ellen" and d.skills["151401"].level["6"].param_list == [1.2]
        assert count == 3
        ram.clear()
        assert not len(ram)
        await offline.fetch_character_details(1514)
        assert count == 6
        with pytest.raises(CacheMissError):
            await offline.fetch_lightcone_details(20000)
    async with cdn.client(offline=True) as c:
        await c.fetch_character_details(1514)
        await c.fetch_character_details(1514)
    assert count == 12


async def test_ram_eviction_and_replacement(cdn):
    ram = RamCache(2)
    async with cdn.client(ram_cache=ram) as c:
        await c.fetch_character_details(1514)
        assert len(ram) == 2
        path = cdn.cache / f"hsr/{BETA}/en/character/1514.json"
        path.write_text('{"name":"Updated name"}', encoding="utf-8")
        assert (await c.fetch_character_details(1514)).name == "Updated name"
    with pytest.raises(InvalidArgumentError):
        RamCache(0)


@pytest.mark.parametrize(
    ("before", "after"),
    [
        ("inflicting Ice DMG", "inflicts Ice DMG"),
        ("得分升高", "得分提高"),
        ("A #1[i]%\nB", "A #2[f1]%\nC"),
        ("", "added"),
        ("removed", ""),
        (" ", " "),
    ],
)
def test_inline_spans_reconstruct_both_strings(before, after):
    spans = compare_text(before, after)
    assert "".join(s.text for s in spans if s.kind != "added") == before
    assert "".join(s.text for s in spans if s.kind != "removed") == after


def test_param_formatting():
    assert plain_text("<icon SpriteName=RecommendLabelFinalityBreak id=0>Finality") == "Finality"
    assert plain_text("{RUBY_B#や}矢{RUBY_E#}じり") == "矢じり"
    assert (
        format_description("<color=#fff>#1[f1]%</color> #2[i] #3[i]", [0.145, 2]) == "14.5% 2 #3[i]"
    )
