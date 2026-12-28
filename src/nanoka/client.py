"""Main entry point for the game clients."""

from __future__ import annotations

from pathlib import Path
from types import TracebackType
from typing import Self

from .cache import RamCache
from .games.hsr import HSRClient


class Nanoka:
    """Own game clients together or construct a standalone client with Nanoka.HSR().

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

    HSR = HSRClient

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
        self.hsr = self.HSR(
            cache_dir=cache_dir,
            ram_cache=ram_cache,
            lang=lang,
            offline=offline,
            base_url=base_url,
            timeout=timeout,
            retries=retries,
            concurrency=concurrency,
        )

    async def __aenter__(self) -> Self:
        await self.hsr.__aenter__()
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        await self.close()

    async def close(self) -> None:
        """Close all game clients. Repeated calls are safe."""
        await self.hsr.close()
