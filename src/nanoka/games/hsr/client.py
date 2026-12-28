"""Public async interface for Honkai: Star Rail data."""

from __future__ import annotations

import warnings
from pathlib import Path
from types import TracebackType
from typing import Self, overload

from ..._http import JsonHTTP
from ..._store import JsonStore
from ...cache import RamCache
from ...errors import InvalidArgumentError, PureFictionWarning
from ...models import Comparison, UpdateReport, Versions
from ._catalogs import ANOMALY, FICTION, HALL, ODYSSEY, SHADOW
from ._endgame import fetch_season, list_seasons
from ._entities import CHARACTER, ITEM, LIGHTCONE, MONSTER, RELICSET, Selector, achievements, fetch
from ._manifest import versions_for
from ._update import update
from .models import (
    Achievements,
    Anomaly,
    ApocalypticShadow,
    CharacterDetail,
    EndgameIDs,
    ForgottenHall,
    ItemDetail,
    LightConeDetail,
    MonsterDetail,
    Odyssey,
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

    @overload
    async def fetch_character_details(
        self, identifier: int | str, versions: str | None = None, lang: str | None = None
    ) -> CharacterDetail: ...

    @overload
    async def fetch_character_details(
        self, identifier: int | str, versions: tuple[str, str], lang: str | None = None
    ) -> Comparison[CharacterDetail]: ...

    async def fetch_character_details(
        self, identifier: int | str, versions: Selector = None, lang: str | None = None
    ) -> CharacterDetail | Comparison[CharacterDetail]:
        """Fetch a character or compare two snapshots by stable ID.

        Args:
            identifier: Numeric ID, digit string or exact localized character name.
            versions: One build, a (before, after) pair, or None for the highest beta.
            lang: Data language. Defaults to the client's language.

        Returns:
            A CharacterDetail or a comparison containing both snapshots and inline edits.
            A snapshot is None if the catalog omits the entry on that side.

        Raises:
            AmbiguousNameError: Multiple IDs match the name.
            NotFoundError: No character matches, or a listed detail is unavailable.
            VersionError: The selector is invalid or the build is unavailable.
            LanguageError: The language is unsupported.
        """
        return await fetch(
            self._store, CHARACTER, identifier, versions, self.lang if lang is None else lang
        )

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
        return await list_seasons(self._store, HALL, version)

    async def fetch_forgottenhall(self, id: int, version: str | None = None) -> ForgottenHall:
        """Fetch the Forgotten Hall / Memory of Chaos season for a listed ID.

        Args:
            id: Integer season ID from list_forgottenhall().
            version: One published build, or None for the highest beta.

        Returns:
            The schedule and full season data in the client's language.

        Raises:
            NotFoundError: The selected build has no such season.
            VersionError: The build is unknown or the selector is invalid.
        """
        return await fetch_season(self._store, HALL, id, version, self.lang)

    async def list_odyssey(self, version: str | None = None) -> EndgameIDs:
        """List Odyssey season IDs by availability.

        Args:
            version: One published build, or None for the highest beta.

        Returns:
            All, live and upcoming IDs. A build without this mode has empty lists.
        """
        return await list_seasons(self._store, ODYSSEY, version)

    async def fetch_odyssey(self, id: int, version: str | None = None) -> Odyssey:
        """Fetch the Odyssey season for a listed ID.

        Args:
            id: Integer season ID from list_odyssey().
            version: One published build, or None for the highest beta.

        Returns:
            The schedule and full season data in the client's language.

        Raises:
            NotFoundError: The selected build has no such season.
            VersionError: The build is unknown or the selector is invalid.
        """
        return await fetch_season(self._store, ODYSSEY, id, version, self.lang)

    async def list_apocalyptic_shadow(self, version: str | None = None) -> EndgameIDs:
        """List Apocalyptic Shadow season IDs by availability.

        Args:
            version: One published build, or None for the highest beta.

        Returns:
            All, live and upcoming IDs. A build without this mode has empty lists.
        """
        return await list_seasons(self._store, SHADOW, version)

    async def fetch_apocalyptic_shadow(
        self, id: int, version: str | None = None
    ) -> ApocalypticShadow:
        """Fetch the Apocalyptic Shadow season for a listed ID.

        Args:
            id: Integer season ID from list_apocalyptic_shadow().
            version: One published build, or None for the highest beta.

        Returns:
            The schedule and full season data in the client's language.

        Raises:
            NotFoundError: The selected build has no such season.
            VersionError: The build is unknown or the selector is invalid.
        """
        return await fetch_season(self._store, SHADOW, id, version, self.lang)

    async def list_anomaly(self, version: str | None = None) -> EndgameIDs:
        """List Anomaly Arbitration season IDs by availability.

        Args:
            version: One published build, or None for the highest beta.

        Returns:
            All, live and upcoming IDs. A build without this mode has empty lists.
        """
        return await list_seasons(self._store, ANOMALY, version)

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
        return await list_seasons(self._store, FICTION, version)

    async def fetch_purefiction(self, id: int, version: str | None = None) -> PureFiction:
        """Fetch the Pure Fiction season for a listed ID.

        Deprecated:
            Pure Fiction is scheduled for removal in game version 5.0.

        Args:
            id: Integer season ID from list_purefiction().
            version: One published build, or None for the highest beta.

        Returns:
            The schedule and full season data in the client's language.

        Raises:
            NotFoundError: The selected build has no such season.
            VersionError: The build is unknown or the selector is invalid.
        """
        _warn_pure_fiction()
        return await fetch_season(self._store, FICTION, id, version, self.lang)
