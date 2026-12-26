"""Remembers the user's choices between runs (for now: the library folder)."""

import json
from pathlib import Path

SETTINGS_FILE = Path.home() / ".phototrapper.json"


def load_settings() -> dict:
    if SETTINGS_FILE.exists():
        return json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
    return {}


def save_settings(settings: dict) -> None:
    SETTINGS_FILE.write_text(json.dumps(settings, indent=2), encoding="utf-8")


def get_library_folder() -> Path | None:
    folder = load_settings().get("library_folder")
    return Path(folder) if folder else None


def set_library_folder(folder: Path) -> None:
    settings = load_settings()
    settings["library_folder"] = str(folder)
    save_settings(settings)
