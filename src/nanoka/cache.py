"""Optional process-local cache for decoded JSON documents."""

from __future__ import annotations

from collections import OrderedDict
from pathlib import Path
from threading import Lock
from typing import Any

from .errors import InvalidArgumentError

Stamp = tuple[int, int, int]


def _stamp(path: Path) -> Stamp:
    info = path.stat()
    return info.st_mtime_ns, info.st_size, info.st_ino


class RamCache:
    """A shareable least-recently-used cache of decoded JSON files.

    Construct once and pass the same object to any number of clients. Entries
    are keyed by absolute file path and invalidated on file replacement.
    Closing a client leaves this caller-owned cache intact.

    Args:
        max_entries: Maximum file count, or None to keep all loaded files.
    """

    def __init__(self, max_entries: int | None = 128) -> None:
        if max_entries is not None and (type(max_entries) is not int or max_entries < 1):
            raise InvalidArgumentError("max_entries must be a positive integer or None.")
        self.max_entries = max_entries
        self._entries: OrderedDict[Path, tuple[Stamp, Any]] = OrderedDict()
        self._lock = Lock()

    def __len__(self) -> int:
        with self._lock:
            return len(self._entries)

    def clear(self) -> None:
        """Release all decoded documents without changing files on disk."""
        with self._lock:
            self._entries.clear()

    def _get(self, path: Path, stamp: Stamp) -> Any:
        with self._lock:
            record = self._entries.get(path)
            if record and record[0] == stamp:
                self._entries.move_to_end(path)
                return record[1]
            self._entries.pop(path, None)
        return None

    def _put(self, path: Path, stamp: Stamp, data: Any) -> None:
        with self._lock:
            self._entries[path] = (stamp, data)
            self._entries.move_to_end(path)
            if self.max_entries is not None and len(self._entries) > self.max_entries:
                self._entries.popitem(last=False)
