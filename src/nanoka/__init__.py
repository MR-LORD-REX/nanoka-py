"""Typed, asynchronous access to Nanoka game data."""

from .cache import RamCache
from .client import Nanoka
from .errors import (
    AmbiguousNameError,
    CacheError,
    CacheMissError,
    ClientClosedError,
    DataError,
    HTTPError,
    InvalidArgumentError,
    LanguageError,
    ManifestError,
    NanokaError,
    NotFoundError,
    PureFictionWarning,
    VersionError,
)
from .games.hsr import HonkaiStarRailClient, HSRClient
from .models import Change, Comparison, TextSpan, UpdateReport, Versions
from .text import compare_text
from .version import __version__

__all__ = [
    "AmbiguousNameError",
    "CacheError",
    "CacheMissError",
    "Change",
    "ClientClosedError",
    "Comparison",
    "DataError",
    "HSRClient",
    "HTTPError",
    "HonkaiStarRailClient",
    "InvalidArgumentError",
    "LanguageError",
    "ManifestError",
    "Nanoka",
    "NanokaError",
    "NotFoundError",
    "PureFictionWarning",
    "RamCache",
    "TextSpan",
    "UpdateReport",
    "VersionError",
    "Versions",
    "__version__",
    "compare_text",
]
