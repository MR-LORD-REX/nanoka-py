"""Selected character snapshots remain typed, small and isolated from cached JSON."""

import json

import pytest
from conftest import BETA, LIVE

from nanoka import Comparison, InvalidArgumentError, RamCache
from nanoka.games.hsr.models import (
    CharacterCharaInfo,
    CharacterDetail,
    CharacterEnhanced,
    CharacterExRanks,
    CharacterGeneral,
    CharacterLightcones,
    CharacterMemosprite,
    CharacterRanks,
    CharacterRelics,
    CharacterSkills,
    CharacterSkillTrees,
    CharacterSkin,
    CharacterStats,
    CharacterTeams,
    CharacterUnique,
)

SECTIONS = [
    ("chara_info", CharacterCharaInfo),
    ("skills", CharacterSkills),
    ("ranks", CharacterRanks),
    ("skill_trees", CharacterSkillTrees),
    ("ex_ranks", CharacterExRanks),
    ("enhanced", CharacterEnhanced),
    ("memosprite", CharacterMemosprite),
    ("unique", CharacterUnique),
    ("stats", CharacterStats),
    ("relics", CharacterRelics),
    ("lightcones", CharacterLightcones),
    ("teams", CharacterTeams),
    ("skin", CharacterSkin),
]


@pytest.fixture
def populated_character(cdn):
    data = cdn.documents[f"hsr/{BETA}/en/character/1514.json"]
    data.update(
        ex_ranks={"7": {"id": 151407, "desc": "Extra rank"}},
        enhanced={"1": {"skills": {"151401": {"name": "Enhanced skill"}}}},
        memosprite={"name": "Companion", "skills": {"151401": {"name": "Companion skill"}}},
        unique={"151401": {"avatar_id": 1514, "desc": "Skill reference", "param": [1]}},
        relics={"set4_id_list": [101]},
        lightcones=[20000],
        teams=[{"member_list": [1514, 1601]}],
        skin={"name": "Outfit", "description": None},
    )


@pytest.mark.parametrize(("section", "model"), SECTIONS)
async def test_typed_section_shape_and_enrichment(cdn, populated_character, section, model):
    async with cdn.client() as client:
        selected = await client.fetch_character_details("Ellen", section=section)
        full = await client.fetch_character_details(1514, section=None)
        assert type(selected) is model
        assert isinstance(full, CharacterDetail)
        assert selected.id == 1514 and selected.version == BETA and selected.lang == "en"
        assert set(selected.model_dump()) == {"id", "version", "lang", section}
        assert getattr(selected, section) == getattr(full, section)
        assert model.model_validate_json(selected.model_dump_json(round_trip=True)) == selected
        if section == "skills":
            assert selected.skills["151401"].id == 151401
            assert selected.skills["151401"].icon.endswith("/SkillIcon_1514_Normal.webp")
            assert selected.skills["151401"].description_at(6) == "Deals 120%."
        elif section == "ranks":
            assert selected.eidolons[0].bg_image_path.endswith("/1514/1514_Rank_1.webp")
        elif section == "memosprite":
            assert selected.memosprite.skills["151401"].icon.endswith("/SkillIcon_1514_Normal.webp")
        # Only complete provider documents are cached, regardless of the selection.
        assert cdn.calls[f"hsr/{BETA}/en/character/1514.json"] == 1


async def test_general_retains_scalars_and_display_urls(cdn):
    data = cdn.documents[f"hsr/{BETA}/ja/character/1514.json"]
    data.update(future_flag=True, future_count=7, future_null=None, future_list=[1, 2])
    async with cdn.client(lang="ja") as client:
        general = await client.fetch_character_details("Ellen", section="general")
        full = await client.fetch_character_details(1514)
        assert type(general) is CharacterGeneral
        assert general.name == full.name and general.lang == "ja"
        assert general.id == 1514 and general.version == BETA
        assert general.path == "destruction" and general.element == "ice" and general.stars == 5
        for field in ("icon", "round_icon", "art", "element_icon", "path_icon"):
            assert getattr(general, field) == getattr(full, field)
        serialized = general.model_dump(mode="json")
        assert serialized["future_flag"] is True and serialized["future_count"] == 7
        assert serialized["future_null"] is None
        assert not any(section in serialized for section, _ in SECTIONS)
        assert "future/mechanic~" not in serialized and "future_list" not in serialized
        assert all(not isinstance(value, (dict, list)) for value in serialized.values())
        assert (
            CharacterGeneral.model_validate_json(general.model_dump_json(round_trip=True))
            == general
        )


@pytest.mark.parametrize(("section", "model"), [("general", CharacterGeneral), *SECTIONS])
async def test_comparisons_use_selected_typed_snapshots(cdn, section, model):
    async with cdn.client() as client:
        pair = await client.fetch_character_details("Ellen", (LIVE, BETA), section=section)
        assert isinstance(pair, Comparison[model])
        assert pair.versions == (LIVE, BETA)
        assert type(pair.before) is type(pair.after) is model
        assert pair.before == await client.fetch_character_details(1514, LIVE, section=section)
        assert pair.after == await client.fetch_character_details(1514, BETA, section=section)
        assert type(pair).model_validate_json(pair.model_dump_json(round_trip=True)) == pair
        if section == "general":
            assert {change.path for change in pair.changes} == {"/desc"}
        else:
            assert all(change.path.startswith(f"/{section}/") for change in pair.changes)
            assert set(pair.before.model_dump()) == {"id", "version", "lang", section}
        if section == "skills":
            assert {change.path for change in pair.changes} == {
                "/skills/151401/level/6/param_list/0"
            }
        identical = await client.fetch_character_details(1514, (BETA, BETA), section=section)
        assert identical.changes == []


@pytest.mark.parametrize(("section", "model"), SECTIONS)
async def test_empty_sections_and_one_sided_comparisons(cdn, section, model):
    async with cdn.client() as client:
        empty = await client.fetch_character_details(1601, section=section)
        assert type(empty) is model
        assert set(empty.model_dump()) == {"id", "version", "lang", section}
        added = await client.fetch_character_details(1601, (LIVE, BETA), section=section)
        assert added.before is None and added.after == empty
        assert len(added.changes) == 1 and added.changes[0].kind == "added"
        assert added.changes[0].path == ""
        assert set(added.changes[0].after) == {"id", section}
        removed = await client.fetch_character_details(1601, (BETA, LIVE), section=section)
        assert removed.before == empty and removed.after is None
        assert removed.changes[0].kind == "removed"


@pytest.mark.parametrize("value", [None, {}])
async def test_empty_memosprite(cdn, value):
    cdn.documents[f"hsr/{BETA}/en/character/1514.json"]["memosprite"] = value
    async with cdn.client() as client:
        result = await client.fetch_character_details(1514, section="memosprite")
        assert result.memosprite is None


@pytest.mark.parametrize("section", ["", "Skills", "eidolons", "name", "missing", 1, True, [], {}])
async def test_invalid_sections_before_io(cdn, section):
    async with cdn.client() as client:
        with pytest.raises(InvalidArgumentError, match="section"):
            await client.fetch_character_details(1514, section=section)
    assert not cdn.calls


async def test_selected_results_do_not_pollute_full_json_or_other_clients(cdn):
    ram = RamCache()
    async with cdn.client(ram_cache=ram) as client:
        skills = await client.fetch_character_details(1514, section="skills")
        skills.skills["151401"].level["6"].param_list[0] = 555
        skills.skills.clear()
        general = await client.fetch_character_details(1514, section="general")
        general.name = "Edited"
    path = cdn.cache / f"hsr/{BETA}/en/character/1514.json"
    cached = json.loads(path.read_text(encoding="utf-8"))
    assert cached == cdn.documents[f"hsr/{BETA}/en/character/1514.json"]
    async with cdn.client(ram_cache=ram, offline=True) as client:
        full = await client.fetch_character_details(1514)
        assert full.name == "Ellen" and full.skills["151401"].level["6"].param_list == [1.2]
        again = await client.fetch_character_details(1514, section="skills")
        assert again.skills == full.skills
    assert cdn.calls[f"hsr/{BETA}/en/character/1514.json"] == 1
