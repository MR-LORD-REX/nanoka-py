"""Public async interface for Honkai: Star Rail data."""

from __future__ import annotations

import warnings
from pathlib import Path
from types import TracebackType
from typing import Literal, Self, overload

from ..._http import JsonHTTP
from ..._store import JsonStore
from ...cache import RamCache
from ...errors import InvalidArgumentError, PureFictionWarning
from ...models import Comparison, UpdateReport, Versions
from ._catalogs import ANOMALY, FICTION, HALL, ODYSSEY, SHADOW, search_term
from ._character_sections import select_section, validate_section
from ._endgame import (
    fetch_season,
    list_seasons,
    search_seasons,
    select_difficulty,
    select_stage,
    validate_difficulty,
    validate_stage,
)
from ._entities import (
    CHARACTER,
    ITEM,
    LIGHTCONE,
    MONSTER,
    RELICSET,
    Selector,
    achievements,
    fetch,
    list_entities,
)
from ._manifest import versions_for
from ._update import update
from .models import (
    Achievements,
    Anomaly,
    ApocalypticShadow,
    CatalogEntry,
    CharacterCharaInfo,
    CharacterDetail,
    CharacterEnhanced,
    CharacterExRanks,
    CharacterGeneral,
    CharacterLightcones,
    CharacterMemosprite,
    CharacterRanks,
    CharacterRelics,
    CharacterSection,
    CharacterSectionComparison,
    CharacterSectionDetail,
    CharacterSkills,
    CharacterSkillTrees,
    CharacterSkin,
    CharacterStats,
    CharacterTeams,
    CharacterUnique,
    EndgameIDs,
    ForgottenHall,
    ItemDetail,
    LightConeDetail,
    MonsterDetail,
    Odyssey,
    OdysseyDifficultyName,
    PureFiction,
    RelicSetDetail,
)


def _warn_pure_fiction() -> None:
    warnings.warn(
        "Pure Fiction is scheduled for removal in Honkai: Star Rail 5.0. "
        "Use a historical build for archived seasons.",
        PureFictionWarning,
        stacklevel=3,
    )


class HSRClient:
    """A reusable client for Nanoka's Honkai: Star Rail JSON documents.

    Wherever a build is accepted, use its exact ID or an alias such as
    `live`, `beta`, `latest`, or `v1` through `v5`. Numbered aliases select
    the current live release's .51 through .55 builds when published.

    Catalog lists and searches use one build (default: highest beta) and the
    client's language. Searches match a nonempty substring of the display
    name, ignoring case, extra whitespace and game markup. Results are sorted
    by numeric ID. No matches return an empty list.

    Args:
        cache_dir: Directory created when the first JSON document is saved.
        ram_cache: Caller-owned decoded JSON cache, or None for disk reads.
        lang: Language for lookups, including achievements and season details.
        offline: Forbid network access and read only existing files.
        base_url: Nanoka CDN origin, including any mirror path prefix.
        timeout: Total timeout for a single HTTP attempt in seconds.
        retries: Additional attempts after a transient failure.
        concurrency: Maximum simultaneous requests.
    """

    def __init__(
        self,
        *,
        cache_dir: str | Path = ".nanoka_cache",
        ram_cache: RamCache | None = None,
        lang: str = "en",
        offline: bool = False,
        base_url: str = "https://static.nanoka.cc",
        timeout: float = 30.0,
        retries: int = 2,
        concurrency: int = 6,
    ) -> None:
        if not isinstance(cache_dir, (str, Path)):
            raise InvalidArgumentError("cache_dir must be a string or pathlib.Path.")
        if ram_cache is not None and not isinstance(ram_cache, RamCache):
            raise InvalidArgumentError("ram_cache must be a RamCache instance or None.")
        if type(offline) is not bool:
            raise InvalidArgumentError("offline must be a boolean.")
        self.lang = lang
        self._store = JsonStore(
            Path(cache_dir), JsonHTTP(base_url, timeout, retries, concurrency), ram_cache, offline
        )

    async def __aenter__(self) -> Self:
        self._store.ensure_open()
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        await self.close()

    async def close(self) -> None:
        """Release the HTTP session, leaving disk and caller-owned RAM caches intact."""
        await self._store.close()

    async def get_versions(self) -> Versions:
        """Read the HSR manifest, downloading it on the first online lookup.

        Use `builds.resolve("v1")` on the result to check the first beta
        without downloading any of its data.

        Returns:
            Published, live and beta builds and available languages.
        """
        return await versions_for(self._store)

    async def update_assets(
        self, version: str | None = None, lang: str | None = None, *, all: bool = False
    ) -> UpdateReport:
        """Download or revalidate JSON data and update the root manifest.

        Args:
            version: One build or alias. Omit for both live and the highest beta.
            lang: A locale folder or alias. Defaults to English.
            all: Download every advertised build in every supported language.
                Use this flag without a version or language.

        Returns:
            Builds and languages processed, download counts and missing optional paths.

        Raises:
            InvalidArgumentError: Options conflict or a selector is invalid.
            CacheMissError: The client is offline.
            HTTPError: An HTTP request failed after retrying.
            DataError: The provider returned malformed data.
        """
        return await update(self._store, version, lang, all=all)

    async def list_characters(self, version: str | None = None) -> list[CatalogEntry]:
        """List character IDs and localized names for one build."""
        return await list_entities(self._store, CHARACTER, version, self.lang)

    async def search_characters(self, query: str, version: str | None = None) -> list[CatalogEntry]:
        """Find all characters whose names contain the query."""
        return await list_entities(self._store, CHARACTER, version, self.lang, search_term(query))

    async def list_lightcones(self, version: str | None = None) -> list[CatalogEntry]:
        """List light cone IDs and localized names for one build."""
        return await list_entities(self._store, LIGHTCONE, version, self.lang)

    async def search_lightcones(self, query: str, version: str | None = None) -> list[CatalogEntry]:
        """Find all light cones whose names contain the query."""
        return await list_entities(self._store, LIGHTCONE, version, self.lang, search_term(query))

    async def list_items(self, version: str | None = None) -> list[CatalogEntry]:
        """List item IDs and localized names for one build."""
        return await list_entities(self._store, ITEM, version, self.lang)

    async def search_items(self, query: str, version: str | None = None) -> list[CatalogEntry]:
        """Find all items whose names contain the query."""
        return await list_entities(self._store, ITEM, version, self.lang, search_term(query))

    async def list_relicsets(self, version: str | None = None) -> list[CatalogEntry]:
        """List relic set IDs and localized names for one build."""
        return await list_entities(self._store, RELICSET, version, self.lang)

    async def search_relicsets(self, query: str, version: str | None = None) -> list[CatalogEntry]:
        """Find all relic sets whose names contain the query."""
        return await list_entities(self._store, RELICSET, version, self.lang, search_term(query))

    async def list_monsters(self, version: str | None = None) -> list[CatalogEntry]:
        """List monster template IDs and localized names, excluding stage variants."""
        return await list_entities(self._store, MONSTER, version, self.lang)

    async def search_monsters(self, query: str, version: str | None = None) -> list[CatalogEntry]:
        """Find all monster templates whose names contain the query."""
        return await list_entities(self._store, MONSTER, version, self.lang, search_term(query))

    @overload
    async def fetch_character_details(
        self,
        identifier: int | str,
        versions: str | None = None,
        lang: str | None = None,
        *,
        section: None = None,
    ) -> CharacterDetail: ...

    @overload
    async def fetch_character_details(
        self,
        identifier: int | str,
        versions: tuple[str, str],
        lang: str | None = None,
        *,
        section: None = None,
    ) -> Comparison[CharacterDetail]: ...

    @overload
    async def fetch_character_details(
        self,
        identifier: int | str,
        versions: str | None = None,
        lang: str | None = None,
        *,
        section: Literal["general"],
    ) -> CharacterGeneral: ...

    @overload
    async def fetch_character_details(
        self,
        identifier: int | str,
        versions: tuple[str, str],
        lang: str | None = None,
        *,
        section: Literal["general"],
    ) -> Comparison[CharacterGeneral]: ...

    @overload
    async def fetch_character_details(
        self,
        identifier: int | str,
        versions: str | None = None,
        lang: str | None = None,
        *,
        section: Literal["chara_info"],
    ) -> CharacterCharaInfo: ...

    @overload
    async def fetch_character_details(
        self,
        identifier: int | str,
        versions: tuple[str, str],
        lang: str | None = None,
        *,
        section: Literal["chara_info"],
    ) -> Comparison[CharacterCharaInfo]: ...

    @overload
    async def fetch_character_details(
        self,
        identifier: int | str,
        versions: str | None = None,
        lang: str | None = None,
        *,
        section: Literal["skills"],
    ) -> CharacterSkills: ...

    @overload
    async def fetch_character_details(
        self,
        identifier: int | str,
        versions: tuple[str, str],
        lang: str | None = None,
        *,
        section: Literal["skills"],
    ) -> Comparison[CharacterSkills]: ...

    @overload
    async def fetch_character_details(
        self,
        identifier: int | str,
        versions: str | None = None,
        lang: str | None = None,
        *,
        section: Literal["ranks"],
    ) -> CharacterRanks: ...

    @overload
    async def fetch_character_details(
        self,
        identifier: int | str,
        versions: tuple[str, str],
        lang: str | None = None,
        *,
        section: Literal["ranks"],
    ) -> Comparison[CharacterRanks]: ...

    @overload
    async def fetch_character_details(
        self,
        identifier: int | str,
        versions: str | None = None,
        lang: str | None = None,
        *,
        section: Literal["skill_trees"],
    ) -> CharacterSkillTrees: ...

    @overload
    async def fetch_character_details(
        self,
        identifier: int | str,
        versions: tuple[str, str],
        lang: str | None = None,
        *,
        section: Literal["skill_trees"],
    ) -> Comparison[CharacterSkillTrees]: ...

    @overload
    async def fetch_character_details(
        self,
        identifier: int | str,
        versions: str | None = None,
        lang: str | None = None,
        *,
        section: Literal["ex_ranks"],
    ) -> CharacterExRanks: ...

    @overload
    async def fetch_character_details(
        self,
        identifier: int | str,
        versions: tuple[str, str],
        lang: str | None = None,
        *,
        section: Literal["ex_ranks"],
    ) -> Comparison[CharacterExRanks]: ...

    @overload
    async def fetch_character_details(
        self,
        identifier: int | str,
        versions: str | None = None,
        lang: str | None = None,
        *,
        section: Literal["enhanced"],
    ) -> CharacterEnhanced: ...

    @overload
    async def fetch_character_details(
        self,
        identifier: int | str,
        versions: tuple[str, str],
        lang: str | None = None,
        *,
        section: Literal["enhanced"],
    ) -> Comparison[CharacterEnhanced]: ...

    @overload
    async def fetch_character_details(
        self,
        identifier: int | str,
        versions: str | None = None,
        lang: str | None = None,
        *,
        section: Literal["memosprite"],
    ) -> CharacterMemosprite: ...

    @overload
    async def fetch_character_details(
        self,
        identifier: int | str,
        versions: tuple[str, str],
        lang: str | None = None,
        *,
        section: Literal["memosprite"],
    ) -> Comparison[CharacterMemosprite]: ...

    @overload
    async def fetch_character_details(
        self,
        identifier: int | str,
        versions: str | None = None,
        lang: str | None = None,
        *,
        section: Literal["unique"],
    ) -> CharacterUnique: ...

    @overload
    async def fetch_character_details(
        self,
        identifier: int | str,
        versions: tuple[str, str],
        lang: str | None = None,
        *,
        section: Literal["unique"],
    ) -> Comparison[CharacterUnique]: ...

    @overload
    async def fetch_character_details(
        self,
        identifier: int | str,
        versions: str | None = None,
        lang: str | None = None,
        *,
        section: Literal["stats"],
    ) -> CharacterStats: ...

    @overload
    async def fetch_character_details(
        self,
        identifier: int | str,
        versions: tuple[str, str],
        lang: str | None = None,
        *,
        section: Literal["stats"],
    ) -> Comparison[CharacterStats]: ...

    @overload
    async def fetch_character_details(
        self,
        identifier: int | str,
        versions: str | None = None,
        lang: str | None = None,
        *,
        section: Literal["relics"],
    ) -> CharacterRelics: ...

    @overload
    async def fetch_character_details(
        self,
        identifier: int | str,
        versions: tuple[str, str],
        lang: str | None = None,
        *,
        section: Literal["relics"],
    ) -> Comparison[CharacterRelics]: ...

    @overload
    async def fetch_character_details(
        self,
        identifier: int | str,
        versions: str | None = None,
        lang: str | None = None,
        *,
        section: Literal["lightcones"],
    ) -> CharacterLightcones: ...

    @overload
    async def fetch_character_details(
        self,
        identifier: int | str,
        versions: tuple[str, str],
        lang: str | None = None,
        *,
        section: Literal["lightcones"],
    ) -> Comparison[CharacterLightcones]: ...

    @overload
    async def fetch_character_details(
        self,
        identifier: int | str,
        versions: str | None = None,
        lang: str | None = None,
        *,
        section: Literal["teams"],
    ) -> CharacterTeams: ...

    @overload
    async def fetch_character_details(
        self,
        identifier: int | str,
        versions: tuple[str, str],
        lang: str | None = None,
        *,
        section: Literal["teams"],
    ) -> Comparison[CharacterTeams]: ...

    @overload
    async def fetch_character_details(
        self,
        identifier: int | str,
        versions: str | None = None,
        lang: str | None = None,
        *,
        section: Literal["skin"],
    ) -> CharacterSkin: ...

    @overload
    async def fetch_character_details(
        self,
        identifier: int | str,
        versions: tuple[str, str],
        lang: str | None = None,
        *,
        section: Literal["skin"],
    ) -> Comparison[CharacterSkin]: ...

    @overload
    async def fetch_character_details(
        self,
        identifier: int | str,
        versions: str | None = None,
        lang: str | None = None,
        *,
        section: CharacterSection | None = None,
    ) -> CharacterDetail | CharacterSectionDetail: ...

    @overload
    async def fetch_character_details(
        self,
        identifier: int | str,
        versions: tuple[str, str],
        lang: str | None = None,
        *,
        section: CharacterSection | None = None,
    ) -> Comparison[CharacterDetail] | CharacterSectionComparison: ...

    @overload
    async def fetch_character_details(
        self,
        identifier: int | str,
        versions: Selector = None,
        lang: str | None = None,
        *,
        section: CharacterSection | None = None,
    ) -> (
        CharacterDetail
        | Comparison[CharacterDetail]
        | CharacterSectionDetail
        | CharacterSectionComparison
    ): ...

    async def fetch_character_details(
        self,
        identifier: int | str,
        versions: Selector = None,
        lang: str | None = None,
        *,
        section: CharacterSection | None = None,
    ) -> (
        CharacterDetail
        | Comparison[CharacterDetail]
        | CharacterSectionDetail
        | CharacterSectionComparison
    ):
        """Fetch a character or compare two snapshots by stable ID.

        Args:
            identifier: Numeric ID, digit string or exact localized character name.
            versions: One build, a (before, after) pair, or None for the highest beta.
            lang: Data language. Defaults to the client's language.
            section: One structured top-level field, general for scalar fields and
                image URLs, or None for the complete character. Only the returned
                data is narrowed. Complete JSON documents are downloaded and cached.

        Returns:
            A CharacterDetail, a small typed section model, or a comparison of the
            requested data. Section models carry id, version, lang and the selected
            typed field. General data also includes name, Path, element and image
            URLs. A comparison snapshot is None if its catalog omits the character.

        Raises:
            InvalidArgumentError: The section is unknown or the identifier is invalid.
            AmbiguousNameError: Multiple IDs match the name.
            NotFoundError: No character matches, or a listed detail is unavailable.
            VersionError: The selector is invalid or the build is unavailable.
            LanguageError: The language is unsupported.
        """
        validate_section(section)
        result = await fetch(
            self._store, CHARACTER, identifier, versions, self.lang if lang is None else lang
        )
        return select_section(result, section)

    @overload
    async def fetch_lightcone_details(
        self, identifier: int | str, versions: str | None = None, lang: str | None = None
    ) -> LightConeDetail: ...

    @overload
    async def fetch_lightcone_details(
        self, identifier: int | str, versions: tuple[str, str], lang: str | None = None
    ) -> Comparison[LightConeDetail]: ...

    async def fetch_lightcone_details(
        self, identifier: int | str, versions: Selector = None, lang: str | None = None
    ) -> LightConeDetail | Comparison[LightConeDetail]:
        """Fetch a light cone or compare two snapshots by stable ID.

        Args:
            identifier: Numeric ID, digit string or exact localized light cone name.
            versions: One build, a (before, after) pair, or None for the highest beta.
            lang: Data language. Defaults to the client's language.

        Returns:
            A LightConeDetail or a comparison containing both snapshots and inline edits.
            A snapshot is None if the catalog omits the entry on that side.

        Raises:
            AmbiguousNameError: Multiple IDs match the name.
            NotFoundError: No light cone matches, or a listed detail is unavailable.
            VersionError: The selector is invalid or the build is unavailable.
            LanguageError: The language is unsupported.
        """
        return await fetch(
            self._store, LIGHTCONE, identifier, versions, self.lang if lang is None else lang
        )

    @overload
    async def fetch_item_details(
        self, identifier: int | str, versions: str | None = None, lang: str | None = None
    ) -> ItemDetail: ...

    @overload
    async def fetch_item_details(
        self, identifier: int | str, versions: tuple[str, str], lang: str | None = None
    ) -> Comparison[ItemDetail]: ...

    async def fetch_item_details(
        self, identifier: int | str, versions: Selector = None, lang: str | None = None
    ) -> ItemDetail | Comparison[ItemDetail]:
        """Fetch an item or compare two snapshots by stable ID.

        Args:
            identifier: Numeric ID, digit string or exact localized item name.
            versions: One build, a (before, after) pair, or None for the highest beta.
            lang: Data language. Defaults to the client's language.

        Returns:
            An ItemDetail or a comparison containing both snapshots and inline edits.
            A snapshot is None if the catalog omits the entry on that side.

        Raises:
            AmbiguousNameError: Multiple IDs match the name.
            NotFoundError: No item matches, or a listed detail is unavailable.
            VersionError: The selector is invalid or the build is unavailable.
            LanguageError: The language is unsupported.
        """
        return await fetch(
            self._store, ITEM, identifier, versions, self.lang if lang is None else lang
        )

    @overload
    async def fetch_relicset_details(
        self, identifier: int | str, versions: str | None = None, lang: str | None = None
    ) -> RelicSetDetail: ...

    @overload
    async def fetch_relicset_details(
        self, identifier: int | str, versions: tuple[str, str], lang: str | None = None
    ) -> Comparison[RelicSetDetail]: ...

    async def fetch_relicset_details(
        self, identifier: int | str, versions: Selector = None, lang: str | None = None
    ) -> RelicSetDetail | Comparison[RelicSetDetail]:
        """Fetch a relic set or compare two snapshots by stable ID.

        Args:
            identifier: Numeric ID, digit string or exact localized relic set name.
            versions: One build, a (before, after) pair, or None for the highest beta.
            lang: Data language. Defaults to the client's language.

        Returns:
            A RelicSetDetail or a comparison containing both snapshots and inline edits.
            A snapshot is None if the catalog omits the entry on that side.

        Raises:
            AmbiguousNameError: Multiple IDs match the name.
            NotFoundError: No relic set matches, or a listed detail is unavailable.
            VersionError: The selector is invalid or the build is unavailable.
            LanguageError: The language is unsupported.
        """
        return await fetch(
            self._store, RELICSET, identifier, versions, self.lang if lang is None else lang
        )

    @overload
    async def fetch_monster_details(
        self, identifier: int | str, versions: str | None = None, lang: str | None = None
    ) -> MonsterDetail: ...

    @overload
    async def fetch_monster_details(
        self, identifier: int | str, versions: tuple[str, str], lang: str | None = None
    ) -> Comparison[MonsterDetail]: ...

    async def fetch_monster_details(
        self, identifier: int | str, versions: Selector = None, lang: str | None = None
    ) -> MonsterDetail | Comparison[MonsterDetail]:
        """Fetch a monster or compare two snapshots by stable ID.

        Args:
            identifier: Template or stage variant ID, digit string, or localized monster name.
            versions: One build, a (before, after) pair, or None for the highest beta.
            lang: Data language. Defaults to the client's language.

        Returns:
            A MonsterDetail or a comparison containing both snapshots and inline edits.
            A snapshot is None if the catalog omits the entry on that side.

        Raises:
            AmbiguousNameError: Multiple IDs match the name.
            NotFoundError: No monster matches, or a listed detail is unavailable.
            VersionError: The selector is invalid or the build is unavailable.
            LanguageError: The language is unsupported.
        """
        return await fetch(
            self._store, MONSTER, identifier, versions, self.lang if lang is None else lang
        )

    async def fetch_achievements(self, version: str | None = None) -> Achievements:
        """Read the complete achievement catalog in the client's language.

        Args:
            version: A single published build or None for the highest beta.

        Returns:
            A typed collection of series containing localized achievements.

        Raises:
            VersionError: The build is unknown or a pair was supplied.
        """
        return await achievements(self._store, version, self.lang)

    async def list_forgottenhall(self, version: str | None = None) -> EndgameIDs:
        """List Forgotten Hall / Memory of Chaos season IDs by availability.

        Args:
            version: One published build, or None for the highest beta.

        Returns:
            All, live and upcoming IDs. A build without this mode has empty lists.
        """
        return await list_seasons(self._store, HALL, version, self.lang)

    async def search_forgottenhall(
        self, query: str, version: str | None = None
    ) -> list[CatalogEntry]:
        """Find Forgotten Hall / Memory of Chaos seasons whose names contain the query."""
        return await search_seasons(self._store, HALL, query, version, self.lang)

    async def fetch_forgottenhall(
        self, id: int, version: str | None = None, *, stage: int | None = None
    ) -> ForgottenHall:
        """Fetch the Forgotten Hall / Memory of Chaos season for a listed ID.

        Args:
            id: Integer season ID from list_forgottenhall().
            version: One published build, or None for the highest beta.
            stage: Displayed floor from 1 to 12, or None for every published floor.
                Includes both halves and any continuation records.

        Returns:
            Season metadata and the selected floor, or all floors when stage is None.
            The complete JSON document is downloaded and cached.

        Raises:
            InvalidArgumentError: The stage is not an integer from 1 to 12.
            NotFoundError: The selected build has no such season or floor.
            VersionError: The build is unknown or the selector is invalid.
        """
        validate_stage(stage, 12)
        season = await fetch_season(self._store, HALL, id, version, self.lang)
        return select_stage(season, stage)

    async def list_odyssey(self, version: str | None = None) -> EndgameIDs:
        """List Odyssey season IDs by availability.

        Args:
            version: One published build, or None for the highest beta.

        Returns:
            All, live and upcoming IDs. A build without this mode has empty lists.
        """
        return await list_seasons(self._store, ODYSSEY, version, self.lang)

    async def search_odyssey(self, query: str, version: str | None = None) -> list[CatalogEntry]:
        """Find Odyssey seasons whose names contain the query."""
        return await search_seasons(self._store, ODYSSEY, query, version, self.lang)

    async def fetch_odyssey(
        self,
        id: int,
        version: str | None = None,
        *,
        difficulty: OdysseyDifficultyName | None = None,
    ) -> Odyssey:
        """Fetch the Odyssey season for a listed ID.

        Args:
            id: Integer season ID from list_odyssey().
            version: One published build, or None for the highest beta.
            difficulty: easy, normal, hard, sojourner, or None for all difficulties.
                Selectors use stable IDs independently of the client's language.

        Returns:
            Season metadata, restrictions, rewards and effects with the selected
            difficulty, or all difficulties when None. Complete JSON is cached.

        Raises:
            InvalidArgumentError: The difficulty selector is unknown.
            NotFoundError: The selected build has no such season or difficulty.
            VersionError: The build is unknown or the selector is invalid.
        """
        validate_difficulty(difficulty)
        season = await fetch_season(self._store, ODYSSEY, id, version, self.lang)
        return select_difficulty(season, difficulty)

    async def list_apocalyptic_shadow(self, version: str | None = None) -> EndgameIDs:
        """List Apocalyptic Shadow season IDs by availability.

        Args:
            version: One published build, or None for the highest beta.

        Returns:
            All, live and upcoming IDs. A build without this mode has empty lists.
        """
        return await list_seasons(self._store, SHADOW, version, self.lang)

    async def search_apocalyptic_shadow(
        self, query: str, version: str | None = None
    ) -> list[CatalogEntry]:
        """Find Apocalyptic Shadow seasons whose names contain the query."""
        return await search_seasons(self._store, SHADOW, query, version, self.lang)

    async def fetch_apocalyptic_shadow(
        self, id: int, version: str | None = None, *, stage: int | None = None
    ) -> ApocalypticShadow:
        """Fetch the Apocalyptic Shadow season for a listed ID.

        Args:
            id: Integer season ID from list_apocalyptic_shadow().
            version: One published build, or None for the highest beta.
            stage: Displayed stage from 1 to 4, or None for every stage.
                Includes both halves and any continuation records.

        Returns:
            Season metadata, all season buffs and the selected stage, or all
            stages when stage is None. Complete JSON is downloaded and cached.

        Raises:
            InvalidArgumentError: The stage is not an integer from 1 to 4.
            NotFoundError: The selected build has no such season or stage.
            VersionError: The build is unknown or the selector is invalid.
        """
        validate_stage(stage, 4)
        season = await fetch_season(self._store, SHADOW, id, version, self.lang)
        return select_stage(season, stage)

    async def list_anomaly(self, version: str | None = None) -> EndgameIDs:
        """List Anomaly Arbitration season IDs by availability.

        Args:
            version: One published build, or None for the highest beta.

        Returns:
            All, live and upcoming IDs. A build without this mode has empty lists.
        """
        return await list_seasons(self._store, ANOMALY, version, self.lang)

    async def search_anomaly(self, query: str, version: str | None = None) -> list[CatalogEntry]:
        """Find Anomaly Arbitration seasons whose names contain the query."""
        return await search_seasons(self._store, ANOMALY, query, version, self.lang)

    async def fetch_anomaly(self, id: int, version: str | None = None) -> Anomaly:
        """Fetch the Anomaly Arbitration season for a listed ID.

        Args:
            id: Integer season ID from list_anomaly().
            version: One published build, or None for the highest beta.

        Returns:
            The schedule and full season data in the client's language.

        Raises:
            NotFoundError: The selected build has no such season.
            VersionError: The build is unknown or the selector is invalid.
        """
        return await fetch_season(self._store, ANOMALY, id, version, self.lang)

    async def list_purefiction(self, version: str | None = None) -> EndgameIDs:
        """List Pure Fiction season IDs by availability.

        Deprecated:
            Pure Fiction is scheduled for removal in game version 5.0.

        Args:
            version: One published build, or None for the highest beta.

        Returns:
            All, live and upcoming IDs. A build without this mode has empty lists.
        """
        _warn_pure_fiction()
        return await list_seasons(self._store, FICTION, version, self.lang)

    async def search_purefiction(
        self, query: str, version: str | None = None
    ) -> list[CatalogEntry]:
        """Find Pure Fiction seasons whose names contain the query.

        Deprecated:
            Pure Fiction is scheduled for removal in game version 5.0.
        """
        _warn_pure_fiction()
        return await search_seasons(self._store, FICTION, query, version, self.lang)

    async def fetch_purefiction(
        self, id: int, version: str | None = None, *, stage: int | None = None
    ) -> PureFiction:
        """Fetch the Pure Fiction season for a listed ID.

        Deprecated:
            Pure Fiction is scheduled for removal in game version 5.0.

        Args:
            id: Integer season ID from list_purefiction().
            version: One published build, or None for the highest beta.
            stage: Displayed stage from 1 to 4, or None for every stage.
                Includes both halves and any continuation records.

        Returns:
            Season metadata, all season effects and the selected stage, or all
            stages when stage is None. Complete JSON is downloaded and cached.

        Raises:
            InvalidArgumentError: The stage is not an integer from 1 to 4.
            NotFoundError: The selected build has no such season or stage.
            VersionError: The build is unknown or the selector is invalid.
        """
        validate_stage(stage, 4)
        _warn_pure_fiction()
        season = await fetch_season(self._store, FICTION, id, version, self.lang)
        return select_stage(season, stage)
