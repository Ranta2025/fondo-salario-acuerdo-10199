"""Small choices of the user kept between sessions. A damaged file only means the default values."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path

FONT_SIZES = (11, 12, 13, 14, 16, 18)
DEFAULT_FONT_SIZE = 13


@dataclass
class Preferences:
    font_size: int = DEFAULT_FONT_SIZE
    last_folder: str = ""
    last_version: str = ""


def load_preferences(path: Path) -> Preferences:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        loaded = Preferences(**{k: v for k, v in data.items() if k in Preferences.__annotations__})
    except (OSError, ValueError, TypeError, AttributeError):
        return Preferences()
    if loaded.font_size not in FONT_SIZES:
        loaded.font_size = DEFAULT_FONT_SIZE
    loaded.last_folder, loaded.last_version = str(loaded.last_folder), str(loaded.last_version)
    return loaded


def save_preferences(path: Path, preferences: Preferences) -> None:
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(asdict(preferences), ensure_ascii=False), encoding="utf-8")
    except OSError:
        pass  # they are only preferences
