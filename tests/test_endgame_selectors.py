"""Filters use displayed floors and stable difficulty IDs without trimming caches."""

import json
from copy import deepcopy

import pytest
from conftest import BETA, LIVE

from nanoka import InvalidArgumentError, NotFoundError, RamCache

pytestmark = pytest.mark.filterwarnings("ignore::nanoka.PureFictionWarning")

MODES = [
    ("forgottenhall", "maze/13.json", 13, 12, 5600),
    ("apocalyptic_shadow", "boss/3023.json", 3023, 4, 30230),
    ("purefiction", "story/2028.json", 2028, 4, 20280),
]


def stage_data(count, offset):
    levels = [
        {
            "id": offset + i,
            "name": f"Floor {i}",
            "challenge": [{"desc": "Clear the stage"}],
            "event_id_list1": [{"monster_list": [{"monster0": 90}]}],
            "event_id_list2": [{"monster_list": [{"monster0": 901}]}],
        }
        for i in range(1, count + 1)
    ]
    end = offset + count
    levels.insert(1, {"id": end + 10, "pre_id": offset + 1})
    # Publish the end of a continuation chain before its direct predecessor.
    levels.extend([{"id": end + 2, "pre_id": end + 1}, {"id": end + 1, "pre_id": end}])
    return levels


@pytest.mark.parametrize(("mode", "path", "identifier", "count", "offset"), MODES)
async def test_displayed_stages_retain_continuations_halves_and_effects(
    cdn, mode, path, identifier, count, offset
):
    key = f"hsr/{BETA}/en/{path}"
    levels = stage_data(count, offset)
    if mode == "forgottenhall":
        cdn.documents[key] = levels
    else:
        data = cdn.documents[key]
        data["level"] = levels
        data["buff"] = {"desc": "Season effect", "param": [2]}
        if mode == "purefiction":
            data["sub_option"] = [{"name": "Secondary effect"}]
        else:
            data["buff_list2"] = [{"desc": "Second side"}]
            data["buff_list3"] = [{"desc": "Third effect"}]
    original = deepcopy(cdn.documents[key])
    ram = RamCache()
    async with cdn.client(ram_cache=ram) as client:
        fetch = getattr(client, f"fetch_{mode}")
        full = await fetch(identifier)
        assert await fetch(identifier, stage=None) == full
        for number in range(1, count + 1):
            selected = await fetch(identifier, stage=number)
            assert type(selected) is type(full)
            assert selected.id == identifier and selected.version == BETA
            assert selected.model_dump(exclude={"level"}) == full.model_dump(exclude={"level"})
            if number == 1:
                expected_ids = [offset + 1, offset + count + 10]
            elif number == count:
                expected_ids = [offset + count, offset + count + 2, offset + count + 1]
            else:
                expected_ids = [offset + number]
            assert [stage.id for stage in selected.stages] == expected_ids
            assert selected.stages[0].monster_ids == [90, 901]
            assert selected.stages[0].challenge[0].desc == "Clear the stage"
        selected.stages[0].event_id_list1.clear()
        selected.level.clear()
        if mode == "purefiction":
            selected.option.clear()
            selected.buff.desc = "Changed"
        assert await fetch(identifier) == full
        assert cdn.documents[key] == original
    cached = json.loads((cdn.cache / key).read_text(encoding="utf-8"))
    assert cached == original
    async with cdn.client(ram_cache=ram, offline=True) as client:
        assert await getattr(client, f"fetch_{mode}")(identifier) == full
    assert cdn.calls[key] == 1


@pytest.mark.parametrize(("mode", "path", "identifier", "maximum", "offset"), MODES)
@pytest.mark.parametrize("stage", [0, -1, 13, True, False, 1.0, "1", [], {}])
async def test_invalid_stages_before_io(cdn, mode, path, identifier, maximum, offset, stage):
    async with cdn.client() as client:
        with pytest.raises(InvalidArgumentError, match="stage"):
            await getattr(client, f"fetch_{mode}")(identifier, stage=stage)
    assert not cdn.calls


@pytest.mark.parametrize(
    ("mode", "identifier"), [("apocalyptic_shadow", 3023), ("purefiction", 2028)]
)
async def test_four_stage_limit_before_io(cdn, mode, identifier):
    async with cdn.client() as client:
        with pytest.raises(InvalidArgumentError, match="1 to 4"):
            await getattr(client, f"fetch_{mode}")(identifier, stage=5)
    assert not cdn.calls


@pytest.mark.parametrize(("mode", "path", "identifier", "count", "offset"), MODES)
async def test_valid_but_unpublished_stage(cdn, mode, path, identifier, count, offset):
    async with cdn.client() as client:
        fetch = getattr(client, f"fetch_{mode}")
        assert (await fetch(identifier, stage=1)).stages[0].id == 12
        with pytest.raises(NotFoundError, match="stage 2"):
            await fetch(identifier, stage=2)


async def test_full_historical_hall_keeps_more_than_twelve_floors(cdn):
    cdn.documents[f"hsr/{LIVE}/en/maze/10.json"] = [
        {"id": i, "name": f"Stage {i}"} for i in range(1, 16)
    ]
    async with cdn.client() as client:
        full = await client.fetch_forgottenhall(10, LIVE)
        assert len(full.stages) == 15
        selected = await client.fetch_forgottenhall(10, LIVE, stage=12)
        assert [stage.id for stage in selected.stages] == [12]
        assert selected.schedule == full.schedule
        with pytest.raises(InvalidArgumentError):
            await client.fetch_forgottenhall(10, LIVE, stage=13)


@pytest.mark.parametrize(
    ("difficulty", "identifier", "node_count"),
    [("easy", 1, 4), ("normal", 2, 6), ("hard", 3, 8), ("sojourner", 4, 13)],
)
async def test_odyssey_difficulty_uses_ids_and_keeps_general_data(
    cdn, difficulty, identifier, node_count
):
    key = f"hsr/{BETA}/ja/odyssey/4001.json"
    data = cdn.documents[key]
    data.update(
        fortune_avatar=[{"id": 1514, "level": 2}],
        fortune=[{"desc": "Fortune effect"}],
        benediction=[{"desc": "Benediction effect"}],
        ban_element=["Fire"],
        special_reward=[{"star": 10, "hcoin": 100}],
    )
    data["difficulty"] = [
        {
            "id": i,
            "name": f"Localized label {5 - i}",
            "avatar_count": i + 3,
            "level": [{"id": 100 * i + j, "order": j} for j in range(1, count + 1)],
        }
        for i, count in reversed([(1, 4), (2, 6), (3, 8), (4, 13)])
    ]
    original = deepcopy(data)
    ram = RamCache()
    async with cdn.client(lang="ja", ram_cache=ram) as client:
        selected = await client.fetch_odyssey(4001, difficulty=difficulty)
        full = await client.fetch_odyssey(4001)
        assert await client.fetch_odyssey(4001, difficulty=None) == full
        assert selected.lang == "ja" and selected.version == BETA
        assert [entry.id for entry in selected.difficulty] == [identifier]
        assert len(selected.stages) == node_count
        assert selected.difficulty[0].avatar_count == identifier + 3
        assert selected.model_dump(exclude={"difficulty"}) == full.model_dump(
            exclude={"difficulty"}
        )
        assert len(full.difficulty) == 4
        selected.difficulty[0].level.clear()
        selected.trial_avatar.clear()
        selected.reward.clear()
        selected.fortune[0].desc = "Edited"
        assert await client.fetch_odyssey(4001) == full
    assert cdn.documents[key] == original
    assert json.loads((cdn.cache / key).read_text(encoding="utf-8")) == original
    async with cdn.client(lang="ja", ram_cache=ram, offline=True) as client:
        assert len((await client.fetch_odyssey(4001, difficulty=difficulty)).stages) == node_count
    assert cdn.calls[key] == 1


@pytest.mark.parametrize("difficulty", ["", "Easy", "missing", 1, True, [], {}])
async def test_invalid_difficulty_before_io(cdn, difficulty):
    async with cdn.client() as client:
        with pytest.raises(InvalidArgumentError, match="difficulty"):
            await client.fetch_odyssey(4001, difficulty=difficulty)
    assert not cdn.calls


async def test_valid_but_missing_odyssey_difficulty(cdn):
    async with cdn.client() as client:
        with pytest.raises(NotFoundError, match="hard"):
            await client.fetch_odyssey(4001, difficulty="hard")
        assert (await client.fetch_odyssey(4001, difficulty="easy")).difficulty[0].id == 1
        assert len((await client.fetch_odyssey(4001)).difficulty) == 1
