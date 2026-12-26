"""The video library: a folder with the video files and a JSON file with their labels.

Layout of the library folder:
    <library>/videos/       the video files
    <library>/library.json  {"<file name>": {"labels": ["fox", "night"]}, ...}
"""

import json
import shutil
from datetime import datetime
from pathlib import Path

NEW_LABEL = "new"  # given to every imported video, remove it once reviewed
VIDEO_EXTENSIONS = {".mp4", ".avi", ".mov", ".mkv", ".mts", ".m4v"}


class Library:
    def __init__(self, folder: Path):
        self.folder = folder
        self.videos_folder = folder / "videos"
        self.index_file = folder / "library.json"
        self.videos_folder.mkdir(parents=True, exist_ok=True)
        self.index = self._load_index()

    # ---- index file -------------------------------------------------------

    def _load_index(self) -> dict:
        if self.index_file.exists():
            return json.loads(self.index_file.read_text(encoding="utf-8"))
        return {}

    def _save_index(self) -> None:
        self.index_file.write_text(json.dumps(self.index, indent=2, ensure_ascii=False), encoding="utf-8")

    # ---- videos -----------------------------------------------------------

    def video_names(self) -> list[str]:
        """All video file names, most recently added first."""
        return sorted(self.index, key=lambda name: (self.index[name].get("imported_at", ""), name), reverse=True)

    def video_path(self, name: str) -> Path:
        return self.videos_folder / name

    def labels_of(self, name: str) -> list[str]:
        return self.index.get(name, {}).get("labels", [])

    def set_labels(self, name: str, labels: list[str]) -> None:
        self.index.setdefault(name, {})["labels"] = labels
        self._save_index()

    def all_labels(self) -> list[str]:
        """Every label used so far, for suggestions."""
        labels = set()
        for entry in self.index.values():
            labels.update(entry.get("labels", []))
        return sorted(labels)

    def add_video(self, source: Path, name: str, labels: list[str] | None = None) -> str:
        """Copy a video file into the library as 'name' and register it. Returns its name."""
        destination = self.video_path(name)
        if source.resolve() != destination.resolve():
            shutil.copy2(source, destination)
        self.index[name] = {
            "labels": list(labels or []),
            "imported_at": datetime.now().isoformat(timespec="seconds"),
        }
        self._save_index()
        return name

    def remove_video(self, name: str) -> None:
        path = self.video_path(name)
        if path.exists():
            path.unlink()
        self.index.pop(name, None)
        self._save_index()

    # ---- import from SD card ---------------------------------------------

    def import_from_folder(self, source_folder: Path, on_progress) -> list[str]:
        """Copy every video found under source_folder (e.g. the SD card).

        The recording date is put in front of the name, because camera traps reuse names.
        Videos already in the library are skipped.
        Every imported video gets the label "new".
        Calls on_progress(number, total) before copying each video.
        Returns the names of the imported videos.
        """
        new_videos = {}  # name in the library -> file to copy
        for file in sorted(source_folder.rglob("*")):
            if file.suffix.lower() not in VIDEO_EXTENSIONS:
                continue
            recorded_at = datetime.fromtimestamp(file.stat().st_mtime)
            name = f"{recorded_at:%Y-%m-%d_%H%M%S}_{file.name}"
            if name not in self.index:
                new_videos[name] = file

        for number, (name, file) in enumerate(new_videos.items(), start=1):
            on_progress(number, len(new_videos))
            self.add_video(file, name, labels=[NEW_LABEL])
        return list(new_videos)
