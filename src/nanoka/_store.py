"""JSON file storage, revalidation and concurrency shared by game clients."""

from __future__ import annotations

import asyncio
import json
import os
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Any, TypeVar
from weakref import WeakValueDictionary

from ._http import JsonHTTP
from ._logging import logger
from .cache import RamCache, Stamp, _stamp
from .errors import CacheError, CacheMissError, DataError, NotFoundError
from .models import UpdateReport

Document = dict[str, Any] | list[Any]
T = TypeVar("T")
Index = dict[str, str | None]


@dataclass(slots=True)
class Refresh:
    index: Index
    report: UpdateReport


def _decode(body: bytes, source: str) -> Document:
    try:
        value = json.loads(body)
    except (ValueError, UnicodeError) as exc:
        raise DataError(f"Invalid JSON in {source}: {exc}") from exc
    if not isinstance(value, (dict, list)):
        raise DataError(f"Expected an object or array in {source}.")
    return value


def _replace(path: Path, body: bytes) -> Stamp:
    """Write to a sibling first so a reader always sees one complete file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = NamedTemporaryFile(dir=path.parent, prefix=f".{path.name}.", delete=False)
    try:
        with temp:
            temp.write(body)
        # Capture the identity of our file before another client can replace it.
        stamp = _stamp(Path(temp.name))
        os.replace(temp.name, path)
        return stamp
    except BaseException:
        Path(temp.name).unlink(missing_ok=True)
        raise


class JsonStore:
    def __init__(
        self,
        root: Path,
        http: JsonHTTP,
        ram: RamCache | None,
        offline: bool,
    ) -> None:
        self.root = root.resolve()
        self.http = http
        self.ram = ram
        self.offline = offline
        self.update_lock = asyncio.Lock()
        self._locks: WeakValueDictionary[str, asyncio.Lock] = WeakValueDictionary()
        self._missing: dict[str, tuple[Stamp, set[str]]] = {}

    def ensure_open(self) -> None:
        self.http.ensure_open()

    async def close(self) -> None:
        await self.http.close()

    def _read(self, key: str) -> Document | None:
        path = self.root / key
        try:
            if self.ram is not None:
                stamp = _stamp(path)
                cached = self.ram._get(path, stamp)
                if isinstance(cached, (dict, list)):
                    return cached
            value = _decode(path.read_bytes(), str(path))
            if self.ram is not None:
                self.ram._put(path, stamp, value)
            return value
        except FileNotFoundError:
            return None
        except (OSError, DataError) as exc:
            raise CacheError(f"Cannot read {path}: {exc}") from exc

    def _write(self, key: str, body: bytes, value: Document) -> None:
        path = self.root / key
        try:
            stamp = _replace(path, body)
            if self.ram is not None:
                self.ram._put(path, stamp, value)
        except OSError as exc:
            raise CacheError(f"Cannot write {path}: {exc}") from exc

    async def _commit(self, key: str, body: bytes, value: Document) -> None:
        # A cancelled asyncio task cannot interrupt a running filesystem thread.
        # Hold the key lock until replacement or temporary-file cleanup finishes.
        write = asyncio.create_task(asyncio.to_thread(self._write, key, body, value))
        try:
            await asyncio.shield(write)
        except asyncio.CancelledError:
            await asyncio.gather(write, return_exceptions=True)
            raise

    async def save(self, key: str, value: Document) -> None:
        body = json.dumps(value, ensure_ascii=False, indent=2).encode("utf-8")
        await self._commit(key, body, value)

    def _read_index(self, key: str) -> Index:
        data = self._read(key)
        if data is None:
            return {}
        if not isinstance(data, dict) or any(
            v is not None and not isinstance(v, str) for v in data.values()
        ):
            raise CacheError(f"Invalid update index at {self.root / key}.")
        return dict(data)

    async def read_index(self, key: str) -> Index:
        return await asyncio.to_thread(self._read_index, key)

    def _is_missing(self, index_key: str, key: str) -> bool:
        """Remember confirmed 404s only until the shared index changes."""
        try:
            stamp = _stamp(self.root / index_key)
        except FileNotFoundError:
            return False
        except OSError as exc:
            raise CacheError(f"Cannot inspect {self.root / index_key}: {exc}") from exc
        record = self._missing.get(index_key)
        if record is None or record[0] != stamp:
            missing = {k for k, v in self._read_index(index_key).items() if v is None}
            record = self._missing[index_key] = stamp, missing
        return key in record[1]

    async def _record_missing(self, index_key: str, key: str) -> None:
        async with self._locks.setdefault(index_key, asyncio.Lock()):
            index = await self.read_index(index_key)
            index[key] = None
            await self.save(index_key, index)

    async def download(self, key: str) -> Document:
        """Read an uncached document before publishing it to the cache."""
        self.ensure_open()
        if self.offline:
            raise CacheMissError(f"Cannot download {key} with offline=True.")
        result = await self.http.get(key)
        if result.status == 404:
            raise NotFoundError(f"Document unavailable at {key}.")
        return await asyncio.to_thread(_decode, result.body, key)

    async def get(
        self,
        key: str,
        parse: Callable[[Document], T],
        *,
        optional: bool = False,
        refresh: Refresh | None = None,
        index_key: str | None = None,
        check_download: Callable[[T], None] | None = None,
    ) -> T | None:
        """Parse cached JSON or validate a download before publishing it to disk."""
        self.ensure_open()
        lock = self._locks.setdefault(key, asyncio.Lock())
        async with lock:
            if optional and refresh is None and index_key:
                if await asyncio.to_thread(self._is_missing, index_key, key):
                    return None
            current: T | None = None
            etag = refresh.index.get(key) if refresh is not None else None
            if refresh is None or etag:
                try:
                    cached = await asyncio.to_thread(self._read, key)
                    if cached is not None:
                        current = parse(cached)
                except (CacheError, DataError):
                    if refresh is None:
                        raise
                    current = None
                if current is not None and refresh is None:
                    return current
            if self.offline:
                raise CacheMissError(f"Missing {key}. Run update_assets() with an online client.")
            response = await self.http.get(key, etag=etag if current is not None else None)
            if response.status == 304:
                assert refresh is not None
                refresh.report.unchanged += 1
                return current
            if response.status == 404:
                if optional:
                    if refresh is not None:
                        refresh.index[key] = None
                        refresh.report.missing.append(key)
                    elif index_key:
                        await self._record_missing(index_key, key)
                    logger.debug("Optional document unavailable at %s", key)
                    return None
                raise NotFoundError(f"Document unavailable at {key}.")
            value = await asyncio.to_thread(_decode, response.body, key)
            parsed = parse(value)
            if check_download:
                await asyncio.to_thread(check_download, parsed)
            await self._commit(key, response.body, value)
            if refresh is not None:
                # None records a confirmed 404. An empty string means no ETag.
                refresh.index[key] = response.etag or ""
                refresh.report.downloaded += 1
            return parsed
