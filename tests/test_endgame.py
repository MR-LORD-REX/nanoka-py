import inspect
from datetime import UTC, datetime

import pytest
from conftest import BETA, LIVE

from nanoka import (
    InvalidArgumentError,
    NotFoundError,
    PureFictionWarning,
    VersionError,
)
from nanoka.games.hsr._endgame import classify
from nanoka.games.hsr.models import (
    Anomaly,
    ApocalypticShadow,
    CatalogEntry,
    EndgameIDs,
    ForgottenHall,
    Odyssey,
    PureFiction,
    Schedule,
    Stage,
)


async def test_hall_and_events(cdn):
    async with cdn.client() as client:
        ids = await client.list_forgottenhall()
        assert ids == EndgameIDs(
            all=[10, 12, 13, 17],
            live=[13],
            upcoming=[17],
            entries=[
                CatalogEntry(id=10, name="Static Hall"),
                CatalogEntry(id=12, name="Past"),
                CatalogEntry(id=13, name="Hall"),
                CatalogEntry(id=17, name="Future"),
            ],
        )
        hall = await client.fetch_forgottenhall(id=ids.live[0])
        assert isinstance(hall, ForgottenHall)
        assert hall.id == 13 and hall.version == BETA
        assert hall.name == "Hall"
        assert isinstance(hall.stages[0], Stage)
        assert hall.stages[0].challenge_special[0].param == 3
        assert hall.stages[0].events[0].monster_list[0].monster_ids == [90, 90]
        assert hall.stages[0].monster_ids == [90]
        assert hall.schedule.begin > hall.schedule.live_begin
        assert (await client.fetch_forgottenhall(17, LIVE)).version == LIVE
        assert (await client.fetch_forgottenhall(10)).schedule.live_begin is None


async def test_odyssey_missing_on_live_and_beta_only_season(cdn):
    async with cdn.client(lang="ja") as client:
        assert (await client.list_odyssey(LIVE)).all == []
        with pytest.raises(NotFoundError):
            await client.fetch_odyssey(4001, LIVE)
        ids = await client.list_odyssey()
        assert ids == EndgameIDs(
            all=[4001],
            live=[],
            upcoming=[4001],
            entries=[CatalogEntry(id=4001, name="First Stellar Voyage")],
        )
        data = await client.fetch_odyssey(ids.upcoming[0])
        assert isinstance(data, Odyssey)
        assert data.difficulty[0].name == "Easy"
        assert data.stages[0].id == 8
        assert data.reward[0].item_list[0].icon.endswith("/itemfigures/2.webp")
        assert data.lang == "ja" and data.ban_path == ["Rogue"]
        assert cdn.calls[f"hsr/{BETA}/ja/odyssey/4001.json"] == 1


async def test_anomaly_inference_from_live_build(cdn):
    async with cdn.client() as client:
        entries = [
            CatalogEntry(id=9, name="Earlier"),
            CatalogEntry(id=12, name="King"),
            CatalogEntry(id=13, name="Wayward Child"),
        ]
        assert await client.list_anomaly() == EndgameIDs(
            all=[9, 12, 13], live=[12], upcoming=[13], entries=entries
        )
        assert await client.list_anomaly(LIVE) == EndgameIDs(
            all=[9, 12], live=[12], upcoming=[], entries=entries[:2]
        )
        data = await client.fetch_anomaly(13)
        assert isinstance(data, Anomaly)
        assert data.id == 13 and data.boss_config.hard_name == "Plight"
        assert [s.id for s in data.stages] == [12, 99]
        assert data.version == BETA


async def test_official_live_window_precedes_undated_anomaly(cdn):
    live = cdn.documents[f"hsr/{LIVE}/maze_peak.json"]
    live["9"].update(live_begin="2000-01-01", live_end="2100-01-01")
    async with cdn.client() as client:
        ids = await client.list_anomaly()
        assert ids.all == [9, 12, 13] and ids.live == [9] and ids.upcoming == [13]
        assert (await client.fetch_anomaly(9)).schedule.live_begin is None
        assert (await client.fetch_anomaly(9, LIVE)).schedule.live_begin.year == 2000


async def test_anomaly_not_in_beta_does_not_promote_old_season(cdn):
    del cdn.documents[f"hsr/{BETA}/maze_peak.json"]["12"]
    async with cdn.client() as client:
        assert await client.list_anomaly() == EndgameIDs(
            all=[9, 13],
            live=[],
            upcoming=[13],
            entries=[CatalogEntry(id=9, name="Earlier"), CatalogEntry(id=13, name="Wayward Child")],
        )


async def test_shadow(cdn):
    async with cdn.client() as client:
        ids = await client.list_apocalyptic_shadow()
        assert ids.live == [3023] and ids.upcoming == []
        data = await client.fetch_apocalyptic_shadow(3023)
        assert isinstance(data, ApocalypticShadow)
        assert data.stages[0].id == 12
        assert data.buff_list1[0].desc == "Bonus"
        assert cdn.calls[f"hsr/{BETA}/en/boss/3023.json"] == 1


async def test_pure_fiction_warns_and_uses_story_folder(cdn):
    async with cdn.client() as client:
        with pytest.warns(PureFictionWarning, match="5.0") as warnings:
            ids = await client.list_purefiction()
        assert warnings[0].filename == __file__
        assert ids.live == [2028]
        with pytest.warns(DeprecationWarning, match="5.0"):
            data = await client.fetch_purefiction(2028)
        assert isinstance(data, PureFiction)
        assert data.option[0].name == "Grit"
        assert data.stages[0].id == 12
        assert cdn.calls[f"hsr/{BETA}/en/story/2028.json"] == 1


async def test_removed_mode_is_optional(cdn):
    del cdn.documents[f"hsr/{BETA}/maze_extra.json"]
    async with cdn.client() as client:
        report = await client.update_assets(version=BETA)
        assert f"hsr/{BETA}/maze_extra.json" in report.missing
        with pytest.warns(PureFictionWarning):
            assert not (await client.list_purefiction()).all
        with pytest.warns(PureFictionWarning), pytest.raises(NotFoundError):
            await client.fetch_purefiction(2028)


@pytest.mark.parametrize(
    "mode", ["forgottenhall", "anomaly", "apocalyptic_shadow", "odyssey", "purefiction"]
)
@pytest.mark.filterwarnings("ignore::nanoka.PureFictionWarning")
async def test_single_build_only_and_no_lang(cdn, mode):
    async with cdn.client() as c:
        list_ids = getattr(c, f"list_{mode}")
        fetch = getattr(c, f"fetch_{mode}")
        assert list(inspect.signature(list_ids).parameters) == ["version"]
        selectors = {
            "forgottenhall": ["stage"],
            "apocalyptic_shadow": ["stage"],
            "purefiction": ["stage"],
            "odyssey": ["difficulty"],
            "anomaly": [],
        }
        assert list(inspect.signature(fetch).parameters) == ["id", "version", *selectors[mode]]
        for name in selectors[mode]:
            parameter = inspect.signature(fetch).parameters[name]
            assert parameter.kind == inspect.Parameter.KEYWORD_ONLY
            assert parameter.default is None
        with pytest.raises(VersionError):
            await list_ids((LIVE, BETA))
        with pytest.raises(VersionError):
            await fetch(9, (LIVE, BETA))
        with pytest.raises(TypeError):
            await fetch(9, lang="en")
        with pytest.raises(InvalidArgumentError):
            await fetch("9")
        with pytest.raises(InvalidArgumentError):
            await fetch(True)
        with pytest.raises(NotFoundError):
            await fetch(999)
        assert all(not path.endswith("999.json") for path in cdn.calls)


def test_window_boundaries_and_precedence_over_test_dates():
    now = datetime(2026, 12, 28, 4, tzinfo=UTC)
    earlier = datetime(2026, 11, 1, tzinfo=UTC)
    later = datetime(2027, 2, 1, tzinfo=UTC)
    items = [
        Schedule(id=1, live_begin=earlier, live_end=now),
        Schedule(id=2, live_begin=now, live_end=later, begin=later),
        Schedule(id=3, begin=earlier, end=later),
        Schedule(id=4, live_begin=later, begin=earlier),
        Schedule(id=5, begin=earlier, end=later),
    ]
    live = {str(item.id): item for item in items[:-1]}
    assert classify(items, now=now, live=live, anomaly=False) == EndgameIDs(
        all=[1, 2, 3, 4, 5], live=[2], upcoming=[4, 5]
    )
    assert classify(items, now=now, live=None, anomaly=False).upcoming == [4]
