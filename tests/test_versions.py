"""HSR beta selectors use the live release and exact published build IDs."""

import pytest
from conftest import LIVE

from nanoka import VersionError, Versions


def test_numbered_betas_follow_the_live_release():
    builds = Versions(
        live="5.0",
        available=["5.0.56", "5.0.54", "5.0.51", "5.0.53", "5.0.52", "5.0.55", "4.8.55"],
        languages=["en"],
    )
    assert [builds.resolve(f"v{i}") for i in range(1, 6)] == [
        "5.0.51",
        "5.0.52",
        "5.0.53",
        "5.0.54",
        "5.0.55",
    ]
    assert builds.resolve(" V2 ") == "5.0.52"
    with pytest.raises(VersionError):
        builds.resolve("v6")


async def test_intermediate_build_does_not_shift_numbered_betas(cdn):
    revision = "4.8.51+17772778"
    cdn.documents["manifest.json"]["hsr"] = {
        "live": LIVE,
        "latest": "4.8.52",
        "available": ["4.8.52", revision, "4.8.51", LIVE, "4.7.55"],
    }
    for version in ("4.8.51", revision, "4.8.52"):
        cdn._build(version)
    async with cdn.client() as client:
        report = await client.update_assets(version="v1")
        assert report.versions == ["4.8.51"]
        pair = await client.fetch_character_details(1514, ("v1", "v2"))
        assert pair.versions == ("4.8.51", "4.8.52")
        assert (await client.fetch_character_details(1514, revision)).version == revision


async def test_unavailable_beta_lists_current_builds_before_fetch(cdn):
    current = ["4.8.51", "4.8.51+17772778", "4.8.52", "4.8.53"]
    cdn.documents["manifest.json"]["hsr"] = {
        "live": LIVE,
        "latest": "4.8.53",
        "available": [*current, LIVE, "4.7.55"],
    }
    async with cdn.client() as client:
        with pytest.raises(VersionError) as exc:
            await client.fetch_character_details(1514, "v5")
    message = str(exc.value)
    assert "v5" in message
    assert f"Current beta versions: {', '.join(current)}" in message
    assert "4.7.55" not in message
    assert set(cdn.calls) == {"manifest.json"}


def test_revision_alone_does_not_publish_the_base_beta():
    revision = "4.8.51+17772778"
    builds = Versions(live=LIVE, available=[revision, "4.8.52"], languages=["en"])
    with pytest.raises(VersionError) as exc:
        builds.resolve("v1")
    assert f"Current beta versions: {revision}, 4.8.52" in str(exc.value)


def test_no_current_beta_does_not_suggest_an_older_release():
    builds = Versions(live=LIVE, available=["4.7.55"], languages=["en"])
    with pytest.raises(VersionError, match="Current beta versions: none"):
        builds.resolve("v1")
