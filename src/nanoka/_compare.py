"""Structural comparison of localized model fields."""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

from pydantic import BaseModel

from .models import Change
from .text import compare_text

_MISSING = object()


def _walk(left: Any, right: Any, path: str) -> Iterator[Change]:
    if left is _MISSING:
        yield Change(path=path, kind="added", after=right)
    elif right is _MISSING:
        yield Change(path=path, kind="removed", before=left)
    elif isinstance(left, dict) and isinstance(right, dict):
        for key in sorted(left.keys() | right.keys()):
            token = key.replace("~", "~0").replace("/", "~1")
            yield from _walk(left.get(key, _MISSING), right.get(key, _MISSING), f"{path}/{token}")
    elif isinstance(left, list) and isinstance(right, list):
        for i in range(max(len(left), len(right))):
            yield from _walk(
                left[i] if i < len(left) else _MISSING,
                right[i] if i < len(right) else _MISSING,
                f"{path}/{i}",
            )
    elif left != right or isinstance(left, bool) != isinstance(right, bool):
        yield Change(path=path, kind="changed", before=left, after=right)


def changes(before: BaseModel | None, after: BaseModel | None) -> list[Change]:
    def data(model: BaseModel | None) -> Any:
        if model is None:
            return _MISSING
        return model.model_dump(mode="json", exclude={"version", "lang"}, round_trip=True)

    result = list(_walk(data(before), data(after), ""))
    for edit in result:
        if isinstance(edit.before, str) or isinstance(edit.after, str):
            edit.spans = compare_text(
                str(edit.before) if edit.before is not None else "",
                str(edit.after) if edit.after is not None else "",
            )
    return result
