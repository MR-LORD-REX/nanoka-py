import pytest
from conftest import BETA, LIVE

from nanoka import (
    ClientClosedError,
    DataError,
    InvalidArgumentError,
    LanguageError,
    RamCache,
    VersionError,
)
from nanoka.games.hsr.models import CatalogEntry


@pytest.mark.parametrize(
    ("kind", "path", "entry_id", "name", "query", "miss"),
    [
        ("characters", "character.json", 1514, "エレン", "ﾚﾝ", "Ellen"),
        ("items", "ja/item_all.json", 1, "星玉", "玉", "Stellar"),
        ("lightcones", "lightcone.json", 20000, "矢じり", "矢じ", "や"),
        ("relicsets", "relicset.json", 134, "The Heretic", "he HER", "134"),
        ("monsters", "monster.json", 90, "Icy Lance", "ＣＹ ＬＡ", "Fire"),
    ],
)
async def test_localized_list_and_search_share_only_the_catalog(
    cdn, kind, path, entry_id, name, query, miss
):
    expected = [CatalogEntry(id=entry_id, name=name)]
    async with cdn.client(lang="ja") as c:
        list_entries = getattr(c, f"list_{kind}")
        search = getattr(c, f"search_{kind}")
        assert await list_entries(version="live") == expected
        assert await search(query=query, version=LIVE) == expected
        assert await search(miss, "live") == []
    assert cdn.calls == {"manifest.json": 1, f"hsr/{LIVE}/{path}": 1}


async def test_numeric_order_duplicate_names_and_unnamed_entries(cdn):
    cdn.documents[f"hsr/{BETA}/monster.json"] = {
        "10": {"en": "<b>Straße</b> Light"},
        "5": {},
        "2": {"en": "Straße Light"},
    }
    first = CatalogEntry(id=2, name="Straße Light")
    last = CatalogEntry(id=10, name="Straße Light")
    async with cdn.client() as c:
        assert await c.list_monsters() == [first, CatalogEntry(id=5, name=None), last]
        assert await c.search_monsters("  ASSE  \t li  ") == [first, last]


async def test_single_build_aliases(cdn):
    first_beta = f"{LIVE}.51"
    cdn.documents["manifest.json"]["hsr"]["available"].append(first_beta)
    cdn.documents[f"hsr/{first_beta}/character.json"] = {"7": {"en": "First beta"}}
    expected = [CatalogEntry(id=7, name="First beta")]
    async with cdn.client() as c:
        assert await c.list_characters() == await c.list_characters("v1") == expected
        assert await c.search_characters("first", "beta") == expected
        assert await c.search_characters("new", "latest") == [
            CatalogEntry(id=1601, name="New character")
        ]


async def test_legacy_item_catalog_fallback(cdn):
    prefix = f"hsr/{BETA}/en"
    del cdn.documents[f"{prefix}/item_all.json"]
    cdn.documents[f"{prefix}/item.json"] = {"1": {"ItemName": "Stellar Jade"}}
    expected = [CatalogEntry(id=1, name="Stellar Jade")]
    async with cdn.client() as c:
        assert await c.list_items() == expected
        assert await c.search_items("jade") == expected
    assert cdn.calls == {"manifest.json": 1, f"{prefix}/item_all.json": 1, f"{prefix}/item.json": 1}


KINDS = [
    "characters",
    "items",
    "lightcones",
    "relicsets",
    "monsters",
    "forgottenhall",
    "odyssey",
    "apocalyptic_shadow",
    "anomaly",
    "purefiction",
]


@pytest.mark.parametrize("kind", KINDS)
@pytest.mark.parametrize("query", [None, 1514, True, [], "", " \t\n ", "<b> </b>"])
@pytest.mark.filterwarnings("ignore::nanoka.PureFictionWarning")
async def test_invalid_search_query_before_io(cdn, kind, query):
    async with cdn.client() as c:
        with pytest.raises(InvalidArgumentError):
            await getattr(c, f"search_{kind}")(query)
    assert not cdn.calls


@pytest.mark.parametrize("kind", KINDS)
@pytest.mark.parametrize("version", ["9.99", (LIVE, BETA)])
@pytest.mark.filterwarnings("ignore::nanoka.PureFictionWarning")
async def test_catalogs_require_one_published_build(cdn, kind, version):
    async with cdn.client() as c:
        with pytest.raises(VersionError):
            await getattr(c, f"list_{kind}")(version)
        with pytest.raises(VersionError):
            await getattr(c, f"search_{kind}")("Ellen", version)
    assert set(cdn.calls) <= {"manifest.json"}


@pytest.mark.parametrize(
    ("mode", "path", "entry_id", "name", "query"),
    [
        ("forgottenhall", "maze.json", 10, "Static Hall", "ATIC  H"),
        ("odyssey", "maze_odyssey.json", 4001, "First Stellar Voyage", "stellar"),
        ("apocalyptic_shadow", "maze_boss.json", 3023, "Storm", "TOR"),
        ("anomaly", "maze_peak.json", 13, "Wayward Child", "CHILD"),
        ("purefiction", "maze_extra.json", 2028, "Story", "sto"),
    ],
)
@pytest.mark.filterwarnings("ignore::nanoka.PureFictionWarning")
async def test_season_names_search_and_offline_cache(cdn, mode, path, entry_id, name, query):
    expected = [CatalogEntry(id=entry_id, name=name)]
    async with cdn.client() as c:
        search = getattr(c, f"search_{mode}")
        assert await search(query) == expected
        assert await search("unmatched") == []
        assert cdn.calls == {"manifest.json": 1, f"hsr/{BETA}/{path}": 1}
        ids = await getattr(c, f"list_{mode}")()
        assert expected[0] in ids.entries
        assert [entry.id for entry in ids.entries] == ids.all
        assert type(ids).model_validate_json(ids.model_dump_json()) == ids
    calls = cdn.calls.copy()
    async with cdn.client(offline=True) as c:
        assert await getattr(c, f"search_{mode}")(query) == expected
    assert cdn.calls == calls


async def test_season_search_uses_client_language_and_single_build(cdn):
    for build in (LIVE, BETA):
        cdn.documents[f"hsr/{build}/maze.json"]["13"]["ja"] = "Localized Hall"
    async with cdn.client(lang="ja") as c:
        expected = [CatalogEntry(id=13, name="Localized Hall")]
        assert await c.search_forgottenhall("localized", "live") == expected
        assert expected[0] in (await c.list_forgottenhall("live")).entries
        assert await c.search_forgottenhall("Hall", "live") == [
            CatalogEntry(id=10, name="Static Hall"),
            *expected,
        ]
        assert await c.search_odyssey("stellar", "live") == []
        assert await c.search_odyssey("stellar", "beta") == [
            CatalogEntry(id=4001, name="First Stellar Voyage")
        ]
        with pytest.raises(LanguageError):
            c.lang = "bad"
            await c.search_forgottenhall("hall")


async def test_pure_fiction_search_preserves_warning(cdn):
    from nanoka import PureFictionWarning

    del cdn.documents[f"hsr/{BETA}/maze_extra.json"]
    async with cdn.client() as c:
        with pytest.warns(PureFictionWarning, match="5.0") as warnings:
            assert await c.search_purefiction("story") == []
        assert warnings[0].filename == __file__


async def test_entity_lists_are_isolated_and_work_offline(cdn):
    ram = RamCache()
    async with cdn.client(ram_cache=ram) as c:
        entries = await c.list_characters()
        entries[0].name = "Mutated"
        entries.clear()
        assert (await c.search_characters("ellen"))[0].name == "Ellen"
        assert (await c.list_monsters())[0].id == 90
        assert await c.search_monsters("901") == []
    calls = cdn.calls.copy()
    async with cdn.client(offline=True, ram_cache=ram) as c:
        assert (await c.list_characters())[0].name == "Ellen"
        assert await c.search_monsters("lance") == [CatalogEntry(id=90, name="Icy Lance")]
    assert cdn.calls == calls
    with pytest.raises(ClientClosedError):
        await c.list_characters()
    with pytest.raises(ClientClosedError):
        await c.search_characters("ellen")


async def test_legacy_items_available_offline(cdn):
    del cdn.documents[f"hsr/{BETA}/en/item_all.json"]
    async with cdn.client() as c:
        await c.list_items()
    async with cdn.client(offline=True) as c:
        assert await c.search_items("jade") == [CatalogEntry(id=1, name="Stellar Jade")]


async def test_invalid_catalog_recovers_without_caching(cdn):
    path = f"hsr/{BETA}/character.json"
    good = cdn.documents[path]
    cdn.documents[path] = {"1514": "Ellen"}
    async with cdn.client() as c:
        with pytest.raises(DataError):
            await c.list_characters()
        assert not (cdn.cache / path).exists()
        cdn.documents[path] = good
        assert await c.search_characters("ellen") == [CatalogEntry(id=1514, name="Ellen")]
