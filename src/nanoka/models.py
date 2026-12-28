"""Shared Pydantic models for manifests, updates, and version comparisons."""

from __future__ import annotations

from typing import Annotated, Generic, Literal, Self, TypeVar

from pydantic import BaseModel, ConfigDict, Field, JsonValue, model_validator

from .errors import VersionError

Build = Annotated[str, Field(pattern=r"^[0-9]+(?:\.[0-9]+)*(?:\+[0-9]+)?$", max_length=64)]
Language = Annotated[str, Field(pattern=r"^[a-z]{2,3}(?:-[a-z]{2,4})?$")]
T = TypeVar("T", bound=BaseModel)


def _build_key(build: str) -> tuple[tuple[int, ...], int, str]:
    release, _, revision = build.partition("+")
    return tuple(map(int, release.split("."))), int(revision or "-1"), build


class Versions(BaseModel):
    """Builds published for one game, ordered by numeric version and build number."""

    live: Build
    latest: Build | None = None
    available: list[Build] = Field(default_factory=list)
    languages: list[Language] = Field(min_length=1)

    @model_validator(mode="after")
    def _normalize(self) -> Self:
        versions = {*self.available, self.live}
        if self.latest:
            versions.add(self.latest)
        self.available = sorted(versions, key=_build_key)
        self.languages = list(dict.fromkeys(self.languages))
        return self

    @property
    def beta(self) -> str:
        """Return the maximum published build, including a possible +build suffix."""
        return self.available[-1]

    def resolve(self, version: str | None) -> str:
        """Select a build for a query.

        Args:
            version: Published version, live, beta, latest, or None for the beta.

        Returns:
            The exact build identifier on the CDN.

        Raises:
            VersionError: The version selector is invalid or unpublished.
        """
        if version is None:
            return self.beta
        if not isinstance(version, str):
            raise VersionError("Expected one version string or None.")
        version = version.strip()
        selected = {"live": self.live, "beta": self.beta, "latest": self.latest or self.beta}.get(
            version.casefold(), version
        )
        if selected not in self.available:
            raise VersionError(
                f"Unknown version {version!r}. Available versions: {self.available}."
            )
        return selected


class UpdateReport(BaseModel):
    """Summary of the JSON documents processed by one successful update."""

    versions: list[str]
    languages: list[str]
    live: str
    beta: str
    downloaded: int = 0
    unchanged: int = 0
    missing: list[str] = Field(default_factory=list)


class TextSpan(BaseModel):
    """One inline run for a comparison view, in display order."""

    kind: Literal["unchanged", "removed", "added"]
    text: str


class Change(BaseModel):
    """One JSON Pointer path and its old and new values."""

    path: str
    kind: Literal["added", "removed", "changed"]
    before: JsonValue = None
    after: JsonValue = None
    spans: list[TextSpan] = Field(default_factory=list)


class Comparison(BaseModel, Generic[T]):
    """Typed snapshots in the order requested and the changes between them."""

    model_config = ConfigDict(extra="forbid")
    versions: tuple[str, str]
    before: T | None
    after: T | None
    changes: list[Change]

    @property
    def sections(self) -> dict[str, list[Change]]:
        """Group edits by top-level field, using an empty key for a whole entry."""
        result: dict[str, list[Change]] = {}
        for change in self.changes:
            field = change.path.removeprefix("/").split("/", 1)[0]
            result.setdefault(field, []).append(change)
        return result
