"""Resolve game sprite names to CDN URLs without opening the URLs."""

from pathlib import PurePosixPath
from urllib.parse import quote

ASSET_ROOT = "https://static.nanoka.cc/assets/hsr"


def image(folder: str, source: str | int) -> str:
    text = str(source)
    if text.startswith(("https://", "http://")):
        return text
    stem = PurePosixPath(text.replace("\\", "/")).stem
    return f"{ASSET_ROOT}/{folder}/{quote(stem)}.webp"


def icon_url(value: str | None) -> str | None:
    if value is None or value == "":
        return None
    if not isinstance(value, str):
        raise ValueError("Expected an image name or URL.")
    name = value.replace("\\", "/")
    lower = name.casefold()
    if lower.startswith(("https://", "http://")):
        return value
    if lower.startswith("spriteoutput/"):
        folder = lower.split("/")[1:-1]
        if folder and folder[0].startswith("item"):
            return image("itemfigures", name)
        if folder:
            return image("/".join(folder), name)
    if lower.startswith("ui/ui3d/rank/"):
        return image("/".join(lower.split("/")[2:-1]), name)
    if lower.startswith("iconrelic"):
        return image("relicfigures", name)
    if lower.startswith("icon"):
        return image("trace", name)
    if lower.startswith("skillicon"):
        return image("skillicons", name)
    return image("itemfigures", name)
