import json
import logging
from collections import Counter

import pytest
from conftest import BETA, LANGUAGES, LIVE, VERSIONS

from nanoka import (
    CacheError,
    CacheMissError,
    DataError,
    HTTPError,
    InvalidArgumentError,
    LanguageError,
    ManifestError,
    Nanoka,
    NotFoundError,
    UpdateReport,
    VersionError,
)


async def test_default_update_json_only(cdn, caplog):
    async with cdn.client(concurrency=3) as client:
        assert not cdn.cache.exists()
        cdn.delay = 0.001
        with caplog.at_level(logging.INFO, "nanoka"):
            report = await client.update_assets()
        assert isinstance(report, UpdateReport)
        assert report.versions == [LIVE, BETA]
        assert report.languages == ["en"]
        assert report.downloaded > 0 and not report.unchanged
        assert f"hsr/{LIVE}/maze_odyssey.json" in report.missing
        assert "HSR update finished" in caplog.text
        assert 1 < cdn.maximum <= 3
        assert cdn.calls["manifest.json"] == 1
        assert all(path.endswith(".json") and "/assets/" not in path for path in cdn.calls)
        assert {p.split("/")[1] for p in cdn.calls if p.startswith("hsr/")} == {LIVE, BETA}
        assert not any("/ja/" in p or "/ko/" in p or "/zh/" in p for p in cdn.calls)
        assert (
            json.loads((cdn.cache / "manifest.json").read_bytes()) == cdn.documents["manifest.json"]
        )
        files = [path for path in cdn.cache.rglob("*") if path.is_file()]
        assert len(files) == report.downloaded + 3
        assert all(path.suffix == ".json" for path in files)
        for version in (LIVE, BETA):
            root = cdn.cache / "hsr" / version
            for name in [
                "character.json",
                "HardLevelGroup.json",
                "en/character/1514.json",
                "en/monster/90.json",
                "en/lightcone/20000.json",
                "en/relicset/134.json",
                "en/item_all.json",
                "en/maze/17.json",
                "en/peak/9.json",
                "en/boss/3023.json",
                "en/story/2028.json",
                "en/achievement/achievement.json",
            ]:
                assert (root / name).is_file()
        assert (cdn.cache / "hsr" / BETA / "en/odyssey/4001.json").is_file()
        assert (await client.get_versions()).beta == BETA
        assert cdn.calls["manifest.json"] == 1


@pytest.mark.parametrize(
    ("options", "builds", "locales"),
    [
        ({"version": "4.8.9", "lang": "JP"}, ["4.8.9"], ["ja"]),
        ({"version": LIVE}, [LIVE], ["en"]),
        ({"lang": "zh-CN"}, [LIVE, BETA], ["zh"]),
        ({"all": True}, VERSIONS, LANGUAGES),
    ],
)
async def test_update_selection(cdn, options, builds, locales):
    async with cdn.client() as client:
        report = await client.update_assets(**options)
    assert report.versions == builds
    assert sorted(report.languages) == sorted(locales)
    assert cdn.calls["manifest.json"] == 1
    for version in VERSIONS:
        expected = int(version in builds)
        for path in ("character.json", "monster.json", "maze.json", "maze_odyssey.json"):
            assert cdn.calls[f"hsr/{version}/{path}"] == expected
        for lang in LANGUAGES:
            for path in (
                "character/1514.json",
                "lightcone/20000.json",
                "monster/90.json",
                "relicset/134.json",
                "item_all.json",
                "maze/17.json",
                "peak/12.json",
                "story/2028.json",
                "boss/3023.json",
                "achievement/achievement.json",
            ):
                assert cdn.calls[f"hsr/{version}/{lang}/{path}"] == expected * (lang in locales)
            if version in builds and lang in locales:
                async with cdn.client(offline=True, lang=lang) as offline:
                    entry = await offline.fetch_character_details(1514, version)
                    assert (entry.version, entry.lang) == (version, lang)
                    assert (await offline.fetch_achievements(version)).series[0].name == lang


async def test_manifest_advertised_locales_and_same_live_beta(cdn):
    cdn.documents["manifest.json"]["hsr"] = {
        "live": LIVE,
        "available": [LIVE, LIVE],
        "languages": ["en", "ko", "en"],
    }
    async with cdn.client() as client:
        report = await client.update_assets()
        assert report.versions == [LIVE]
        report = await client.update_assets(all=True)
        assert report.languages == ["en", "ko"]
        assert not any("/ja/" in p for p in cdn.calls)
        with pytest.raises(LanguageError):
            await client.fetch_character_details(1514, lang="ja")


async def test_refresh_conditional_etags_and_repair(cdn):
    async with cdn.client() as client:
        initial = await client.update_assets(version=LIVE)
        missing = f"hsr/{LIVE}/en/character/1514.json"
        corrupt = f"hsr/{LIVE}/character.json"
        (cdn.cache / missing).unlink()
        (cdn.cache / corrupt).write_text("broken")
        report = await client.update_assets(version=LIVE)
        assert report.downloaded == 2
        assert report.unchanged == initial.downloaded - 2 == sum(cdn.conditional.values())
        assert not cdn.conditional[missing] and not cdn.conditional[corrupt]
        assert (await client.fetch_character_details(1514, LIVE)).name == "Ellen"
        assert cdn.calls["manifest.json"] == 2


@pytest.mark.parametrize(
    ("options", "error"),
    [
        ({"all": True, "version": LIVE}, InvalidArgumentError),
        ({"all": True, "lang": "en"}, InvalidArgumentError),
        ({"all": 1}, InvalidArgumentError),
        ({"version": "../bad"}, VersionError),
        ({"lang": "../bad"}, LanguageError),
        ({"lang": "fr"}, LanguageError),
        ({"version": (BETA, LIVE)}, VersionError),
    ],
)
async def test_invalid_selections(cdn, options, error):
    async with cdn.client() as client:
        with pytest.raises(error):
            await client.update_assets(**options)
    assert set(cdn.calls) <= {"manifest.json"}
    assert not cdn.cache.exists()


@pytest.mark.parametrize("invalid", [{}, {"hsr": {}}, {"hsr": {"live": "../../x"}}, []])
async def test_bad_manifest_is_not_published(cdn, invalid):
    async with cdn.client() as client:
        await client.get_versions()
        original = (cdn.cache / "manifest.json").read_bytes()
        cdn.documents["manifest.json"] = invalid
        with pytest.raises(ManifestError):
            await client.update_assets()
        assert (cdn.cache / "manifest.json").read_bytes() == original


async def test_partial_failure_keeps_previous_manifest_and_file(cdn):
    async with cdn.client(retries=0) as client:
        await client.update_assets(version=LIVE)
        key = f"hsr/{LIVE}/character.json"
        cached = (cdn.cache / key).read_bytes()
        old = (cdn.cache / "manifest.json").read_bytes()
        cdn.documents["manifest.json"]["hsr"]["latest"] = "4.9"
        cdn.documents[key] = b"<html>not JSON</html>"
        with pytest.raises(DataError):
            await client.update_assets(version=LIVE)
        assert (cdn.cache / key).read_bytes() == cached
        assert (cdn.cache / "manifest.json").read_bytes() == old
        assert cdn.active == 0
        cdn.errors[key] = [404]
        with pytest.raises(NotFoundError):
            await client.update_assets(version=LIVE)


async def test_transient_http_retry_and_permanent_failure(cdn):
    cdn.errors["manifest.json"] = [503]
    async with cdn.client(retries=1) as client:
        assert (await client.get_versions()).beta == BETA
        assert cdn.calls["manifest.json"] == 2
        cdn.errors[f"hsr/{BETA}/character.json"] = [403]
        with pytest.raises(HTTPError) as got:
            await client.fetch_character_details(1514)
        assert got.value.status == 403
        assert got.value.url.endswith(f"{BETA}/character.json")
        assert cdn.calls[f"hsr/{BETA}/character.json"] == 1


async def test_offline_and_corrupt_disk(cdn):
    async with cdn.client(offline=True) as client:
        with pytest.raises(CacheMissError):
            await client.get_versions()
        with pytest.raises(CacheMissError):
            await client.update_assets()
    assert cdn.calls == Counter()
    cdn.cache.mkdir()
    (cdn.cache / "manifest.json").write_text("{bad file")
    async with cdn.client() as client:
        with pytest.raises(CacheError):
            await client.get_versions()


async def test_default_cache_created_on_first_lookup(cdn, monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    async with Nanoka(base_url=cdn.base_url) as client:
        cache = tmp_path / ".nanoka_cache"
        assert not cache.exists()
        await client.hsr.get_versions()
        assert (cache / "manifest.json").is_file()
