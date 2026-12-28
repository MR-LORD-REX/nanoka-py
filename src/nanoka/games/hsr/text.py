"""HSR markup and parameter formatting for presentation and comparisons."""

import re
from collections.abc import Sequence
from decimal import ROUND_HALF_UP, Decimal

_RUBY = re.compile(r"\{RUBY_(?:B|E)#[^}]*\}")
_TAGS = re.compile(
    r"</?(?:unbreak|color|u|b|i|s|size|em|strong|align)(?:=[^>]*)?>|<icon\b[^>]*>", re.I
)
_PARAM = re.compile(r"#(\d+)\[(i|f\d*)\](%)?")


def plain_text(value: str) -> str:
    """Remove HSR ruby readings and style tags while preserving the actual text.

    Args:
        value: Provider text, with or without game markup.

    Returns:
        Plain text with line breaks and unexpanded placeholders preserved.
    """
    return _TAGS.sub("", _RUBY.sub("", value)).replace("\\n", "\n")


def format_description(value: str, params: Sequence[float | int]) -> str:
    """Resolve numbered HSR description placeholders for one rank or level.

    Args:
        value: Original description with tokens such as #1[i]% or #2[f1].
        params: Published numbers in their original order.

    Returns:
        Plain text with scaled percentages and known parameters filled in.
        Unknown tokens are retained for the caller.
    """

    def replace(match: re.Match[str]) -> str:
        position, kind, percent = match.groups()
        idx = int(position) - 1
        if not 0 <= idx < len(params):
            return match.group()
        number = Decimal(str(params[idx])) * (100 if percent else 1)
        places = 0 if kind == "i" else int(kind[1:] or "1")
        if places > 10:
            return match.group()
        rounded = number.quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP)
        return f"{rounded:.{places}f}{percent or ''}"

    return _PARAM.sub(replace, plain_text(value))
