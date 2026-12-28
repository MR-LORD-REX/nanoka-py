"""Read HSR release and locale metadata from Nanoka's multi-game manifest."""

from __future__ import annotations

from pydantic import ValidationError

from ..._store import Document, JsonStore
from ...errors import LanguageError, ManifestError
from ...models import Versions

LANGUAGES = ("en", "zh", "ja", "ko")
_ALIASES = {
    "en-us": "en",
    "en-gb": "en",
    "english": "en",
    "zh-cn": "zh",
    "zh-hans": "zh",
    "zh-sg": "zh",
    "cn": "zh",
    "chs": "zh",
    "chinese": "zh",
    "ja-jp": "ja",
    "jp": "ja",
    "japanese": "ja",
    "ko-kr": "ko",
    "kr": "ko",
    "korean": "ko",
}


def language(value: str, versions: Versions) -> str:
    if not isinstance(value, str):
        raise LanguageError("Language must be a string.")
    key = value.strip().lower().replace("_", "-")
    lang = _ALIASES.get(key, key)
    if lang not in versions.languages:
        raise LanguageError(f"Unsupported language {value!r}. Available: {versions.languages}.")
    return lang


def parse_manifest(document: Document) -> Versions:
    entry = document.get("hsr") if isinstance(document, dict) else None
    if not isinstance(entry, dict):
        raise ManifestError("manifest.json must contain an hsr object.")
    # The CDN currently advertises builds only, with four HSR locale folders.
    locales = entry.get("languages", entry.get("locales", LANGUAGES))
    try:
        return Versions.model_validate({**entry, "languages": locales})
    except ValidationError as exc:
        raise ManifestError(f"Invalid HSR manifest: {exc}") from exc


async def versions_for(store: JsonStore) -> Versions:
    value = await store.get("manifest.json", parse_manifest)
    assert value is not None
    return value
