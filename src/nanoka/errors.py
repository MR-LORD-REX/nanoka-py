"""Exceptions raised by Nanoka's data clients."""


class NanokaError(Exception):
    """Base class for library errors."""


class InvalidArgumentError(NanokaError, ValueError):
    """An identifier, version selector, or client option is invalid."""


class VersionError(InvalidArgumentError):
    """A build is unavailable or a version selector has the wrong shape."""


class LanguageError(InvalidArgumentError):
    """A language is unavailable for the requested game."""


class NotFoundError(NanokaError, LookupError):
    """A catalog has no matching entry, mode, or detail document."""


class AmbiguousNameError(NanokaError, LookupError):
    """More than one catalog entry has the requested name."""

    def __init__(self, name: str, ids: list[int]) -> None:
        self.name = name
        self.ids = sorted(ids)
        super().__init__(f"Multiple matches for {name!r}. Choose an ID from {self.ids}.")


class CacheError(NanokaError):
    """A cache file could not be read, validated, or replaced."""


class CacheMissError(CacheError):
    """A required file is missing while the client is offline."""


class DataError(NanokaError):
    """Nanoka returned invalid JSON or an unexpected data structure."""


class ManifestError(DataError):
    """The published or cached manifest cannot be used for version selection."""


class HTTPError(NanokaError):
    """An HTTP request failed after retries, or the server rejected it."""

    def __init__(self, url: str, status: int | None, reason: str) -> None:
        self.url = url
        self.status = status
        super().__init__(f"GET {url} failed ({status or 'transport'}): {reason}")


class ClientClosedError(NanokaError):
    """A closed client was reused."""


class PureFictionWarning(DeprecationWarning):
    """Pure Fiction is scheduled for removal in game version 5.0."""
