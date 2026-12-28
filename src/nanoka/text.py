"""Inline word comparisons for clients that display Nanoka-style edits."""

import re
from difflib import SequenceMatcher

from .models import TextSpan

_TOKEN = re.compile(
    r"\s+|#\d+\[[a-z]\d*\]%?|\d+(?:\.\d+)?%?|"
    r"[\u3040-\u30ff\u3400-\u9fff\uac00-\ud7af]|"
    r"(?:(?![\u3040-\u30ff\u3400-\u9fff\uac00-\ud7af])\w)+|.",
    re.DOTALL,
)


def compare_text(before: str, after: str) -> list[TextSpan]:
    """Split two strings into ordered unchanged, removed and added runs.

    Args:
        before: Text in the first build.
        after: Text in the second build.

    Returns:
        Spans that reconstruct either string by omitting the opposite edit kind.
        Whitespace, punctuation and provider placeholders are retained.
    """
    left, right = _TOKEN.findall(before), _TOKEN.findall(after)
    parts: list[TextSpan] = []
    matcher = SequenceMatcher(None, left, right, autojunk=max(len(left), len(right)) > 2000)
    for op, i, j, k, end in matcher.get_opcodes():
        if op == "equal":
            parts.append(TextSpan(kind="unchanged", text="".join(left[i:j])))
        else:
            if i != j:
                parts.append(TextSpan(kind="removed", text="".join(left[i:j])))
            if k != end:
                parts.append(TextSpan(kind="added", text="".join(right[k:end])))
    return parts
