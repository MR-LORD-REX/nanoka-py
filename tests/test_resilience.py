"""Edge cases from mixed builds, missing optional documents and partial refreshes."""

import asyncio
import json
from threading import Event

import pytest
from conftest import BETA, LIVE

from nanoka import (
    CacheError,
    CacheMissError,
    DataError,
    HSRClient,
    InvalidArgumentError,
    RamCache,
    Versions,
)
from nanoka.games.hsr.models import CharacterDetail


def test_minimum_version_and_revision_sort_order():
    builds = Versions(
        live="4.8",
        latest="4.8.9+100",
        available=["4.8.10+5", "4.8+100", "4.8.10+20", "4.8.10", "4.8.10"],
        languages=["en"],
    )
    assert builds.available == ["4.8", "4.8+100", "4.8.9+100", "4.8.10", "4.8.10+5", "4.8.10+20"]
    assert builds.resolve(None) == builds.resolve("beta") == "4.8.10+20"
    assert builds.resolve("latest") == "4.8.9+100"


@pytest.mark.parametrize(
    "options",
    [
        {"retries": -1},
        {"retries": 0.2},
        {"timeout": 0},
        {"timeout": float("nan")},
        {"concurrency": 0},
        {"concurrency": 2.5},
        {"base_url": "file:///non-http"},
        {"base_url": "http://[invalid"},
        {"base_url": "https://example.com/?foo"},
        {"base_url": "https://example.com:invalid"},
        {"base_url": 5},
        {"cache_dir": None},
        {"ram_cache": True},
        {"offline": "False"},
    ],
)
def test_bad_client_options(options):
    with pytest.raises(InvalidArgumentError):
        HSRClient(**options)


async def test_missing_optional_files_remembered_and_rechecked_on_update(cdn):
    key = f"hsr/{LIVE}/maze_odyssey.json"
    async with cdn.client() as hsr:
        assert not (await hsr.list_odyssey("live")).all
        assert not (await hsr.list_odyssey("live")).all
        assert cdn.calls[key] == 1
        await hsr.update_assets("live")
        assert cdn.calls[key] == 2

    async with cdn.client() as another:
        assert not (await another.list_odyssey("live")).all
        assert cdn.calls[key] == 2
        cdn.documents[key] = {"4001": {"en": "Late arrival"}}
        await another.update_assets("live")
        assert (await another.list_odyssey("live")).all == [4001]
        assert cdn.calls[key] == 3


async def test_offline_calendar_needs_confirmation_of_missing_catalog(cdn):
    key = f"hsr/{LIVE}/maze_odyssey.json"
    async with cdn.client() as hsr:
        await hsr.fetch_odyssey(4001)
    async with cdn.client(offline=True) as offline:
        with pytest.raises(CacheMissError, match="maze_odyssey"):
            await offline.list_odyssey()
        async with cdn.client() as online:
            assert (await online.list_odyssey()).upcoming == [4001]
        assert (await offline.list_odyssey()).upcoming == [4001]
        assert not (await offline.list_odyssey(LIVE)).all
        assert cdn.calls[key] == 1


async def test_negative_cache_expires_after_another_client_refreshes(cdn):
    key = f"hsr/{LIVE}/maze_odyssey.json"
    ram = RamCache()
    async with cdn.client(ram_cache=ram) as first, cdn.client(ram_cache=ram) as second:
        assert not (await first.list_odyssey(LIVE)).all
        assert not (await first.list_odyssey(LIVE)).all
        cdn.documents[key] = {"4001": {"en": "Late arrival"}}
        await second.update_assets(LIVE)
        assert (await first.list_odyssey(LIVE)).all == [4001]
        assert cdn.calls[key] == 2


@pytest.mark.parametrize(
    ("path", "invalid", "method", "args"),
    [
        (
            "en/character/1514.json",
            {"skills": {"1": {"level": "bad"}}},
            "fetch_character_details",
            (1514,),
        ),
        ("en/monster/90.json", {"id": 91}, "fetch_monster_details", (90,)),
        ("en/lightcone/20000.json", {}, "fetch_lightcone_details", (20000,)),
        ("en/relicset/134.json", {"parts": []}, "fetch_relicset_details", (134,)),
        ("en/item_all.json", {"1": {"item_comefrom": 3}}, "fetch_item_details", (1,)),
        ("en/achievement/achievement.json", {"1": {"list": [{}]}}, "fetch_achievements", ()),
        ("en/maze/13.json", [{"name": "Missing ID"}], "fetch_forgottenhall", (13,)),
        ("en/peak/13.json", {"id": 99, "pre_level": []}, "fetch_anomaly", (13,)),
        ("en/odyssey/4001.json", {"difficulty": [{}]}, "fetch_odyssey", (4001,)),
        ("maze_boss.json", {"3023": {"live_begin": "unknown"}}, "list_apocalyptic_shadow", ()),
    ],
)
async def test_bad_data_is_never_cached_and_next_fetch_recovers(cdn, path, invalid, method, args):
    key = f"hsr/{BETA}/{path}"
    good = cdn.documents[key]
    cdn.documents[key] = invalid
    async with cdn.client(ram_cache=RamCache()) as hsr:
        lookup = getattr(hsr, method)
        with pytest.raises(DataError):
            await lookup(*args)
        assert not (cdn.cache / key).exists()
        cdn.documents[key] = good
        assert await lookup(*args)
        assert cdn.calls[key] == 2
        assert json.loads((cdn.cache / key).read_bytes()) == good


async def test_failed_refresh_preserves_previous_model(cdn):
    key = f"hsr/{LIVE}/en/character/1514.json"
    async with cdn.client(ram_cache=RamCache()) as hsr:
        await hsr.update_assets(LIVE)
        old = await hsr.fetch_character_details(1514, LIVE)
        original = (cdn.cache / key).read_bytes()
        cdn.documents[key] = b'{"skills":{"1":{"level":"bad"}}}'
        with pytest.raises(DataError, match="skills"):
            await hsr.update_assets(LIVE)
        assert (cdn.cache / key).read_bytes() == original
        assert await hsr.fetch_character_details(1514, LIVE) == old


async def test_failed_write_preserves_json_and_does_not_leave_temp_files(cdn, monkeypatch):
    from nanoka import _store

    async with cdn.client() as hsr:
        await hsr.get_versions()
        expected = (cdn.cache / "manifest.json").read_bytes()

        def fail_replace(*_args):
            raise PermissionError("read only")

        monkeypatch.setattr(_store.os, "replace", fail_replace)
        with pytest.raises(CacheError, match="read only"):
            await hsr.update_assets(LIVE)
        assert expected == (cdn.cache / "manifest.json").read_bytes()
        assert not any(f for f in cdn.cache.rglob("*") if f.is_file() and f.name.startswith("."))


async def test_cancellation_waits_for_an_in_progress_file_replacement(cdn, monkeypatch):
    from nanoka import _store

    started, release = asyncio.Event(), Event()
    loop = asyncio.get_running_loop()
    replace = _store.os.replace

    def held_replace(source, target):
        loop.call_soon_threadsafe(started.set)
        assert release.wait(timeout=10)
        replace(source, target)

    async with cdn.client() as hsr:
        monkeypatch.setattr(_store.os, "replace", held_replace)
        request = asyncio.create_task(hsr.get_versions())
        try:
            await asyncio.wait_for(started.wait(), timeout=5)
            request.cancel()
            await asyncio.sleep(0)
            assert not request.done()
        finally:
            release.set()
        with pytest.raises(asyncio.CancelledError):
            await request
        assert (
            json.loads((cdn.cache / "manifest.json").read_bytes()) == cdn.documents["manifest.json"]
        )
        assert (await hsr.get_versions()).beta == BETA
        assert cdn.calls["manifest.json"] == 1


async def test_new_manifest_applies_to_all_clients_sharing_ram(cdn):
    ram = RamCache(max_entries=None)
    async with cdn.client(ram_cache=ram) as first, cdn.client(ram_cache=ram) as second:
        assert (await first.get_versions()).beta == BETA
        cdn.documents["manifest.json"]["hsr"] = {"live": LIVE, "latest": LIVE, "available": [LIVE]}
        assert (await second.get_versions()).beta == BETA
        await second.update_assets()
        assert (await first.fetch_character_details(1514)).version == LIVE


async def test_duplicate_updates_are_serialized(cdn):
    cdn.delay = 0.001
    async with cdn.client(concurrency=2) as hsr:
        first, second = await asyncio.gather(hsr.update_assets(LIVE, "ja"), hsr.update_assets(LIVE))
        assert first.downloaded and second.unchanged
        index = json.loads((cdn.cache / "hsr" / LIVE / "index.json").read_bytes())
        assert index[f"hsr/{LIVE}/ja/character/1514.json"]
        assert index[f"hsr/{LIVE}/en/character/1514.json"]
        assert cdn.maximum <= 2


async def test_invalid_catalog_keys_never_become_paths(cdn):
    key = f"hsr/{LIVE}/character.json"
    cdn.documents[key] = {"../bad": {"en": "invalid"}}
    async with cdn.client() as hsr:
        with pytest.raises(DataError):
            await hsr.update_assets(LIVE)
    assert not (cdn.cache / key).exists()
    assert not any("bad" in p for p in cdn.calls)


def test_memosprite_and_extra_skill_icon_matching():
    data = CharacterDetail.model_validate(
        {
            "id": 1402,
            "version": LIVE,
            "lang": "en",
            "skills": {"1": {"type": "Normal"}, "2": {"type": "Normal"}},
            "memosprite": {"skills": {"1140201": {"type": "Servant"}}},
            "skill_trees": {
                "point01": {"1": {"icon": "SkillIcon_1402_Normal.png", "level_up_skill_id": [1]}},
                "point19": {
                    "1": {"icon": "SkillIcon_11402_Servant01.png", "level_up_skill_id": [1140201]}
                },
            },
        }
    )
    assert data.skills["1"].icon == data.skills["2"].icon
    assert data.memosprite.skills["1140201"].icon.endswith("SkillIcon_11402_Servant01.webp")
    assert data.memosprite.skills["1140201"].id == 1140201
