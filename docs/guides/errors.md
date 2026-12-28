# Errors and logging

All client errors derive from `nanoka.NanokaError`. Import a more specific
exception to distinguish an absent entry from a network failure.

```python
from nanoka import AmbiguousNameError, HSRClient, NotFoundError


async def find(hsr: HSRClient, name: str) -> None:
    try:
        character = await hsr.fetch_character_details(name)
    except AmbiguousNameError as error:
        print("Choose a character ID", error.ids)
    except NotFoundError:
        print("No character in this build")
    else:
        print(character.id, character.name)
```

| Exception | When it occurs |
| --- | --- |
| `InvalidArgumentError` | Invalid ID, client option, or conflicting update options |
| `VersionError` | Unknown build or invalid version pair |
| `LanguageError` | Locale unavailable for this game |
| `NotFoundError` | No matching entry, season, or required document |
| `AmbiguousNameError` | Several IDs share a name. Inspect `ids` and retry with one of them |
| `HTTPError` | Transport or status failure. Inspect `url` and `status` |
| `DataError` | Invalid response JSON or unexpected data structure |
| `ManifestError` | Invalid HSR version metadata |
| `CacheError` | Unreadable or corrupt file, or failure to write to the cache |
| `CacheMissError` | Required data absent in offline mode |
| `ClientClosedError` | Reusing a closed client |

`PureFictionWarning` is a subclass of `DeprecationWarning`. Python normally filters
deprecation warnings from libraries. Use `warnings.simplefilter("always", PureFictionWarning)`
in a script to surface them.

## Logging

The library uses the `nanoka` logger with a null handler. Applications control
formatting and verbosity. At `INFO` it reports synchronization progress, and at
`DEBUG` it includes individual JSON request paths and statuses.

```python
import logging

logging.basicConfig(level=logging.WARNING)
logging.getLogger("nanoka").setLevel(logging.INFO)
```

The defaults allow six concurrent requests, a 30-second timeout per attempt,
and two retries for transient errors. Configure `concurrency`, `timeout`, and
`retries` at construction.
