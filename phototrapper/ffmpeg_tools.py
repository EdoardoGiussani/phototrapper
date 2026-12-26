"""Thin wrappers around the ffmpeg command line tool for cutting and exporting."""

import os
import shutil
import subprocess
from pathlib import Path

# Places where ffmpeg.exe may be, besides the PATH:
# a 'bin' folder next to this project, or where 'winget install Gyan.FFmpeg' puts it.
KNOWN_LOCATIONS = [
    Path(__file__).resolve().parent.parent / "bin" / "ffmpeg.exe",
    Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft" / "WinGet" / "Links" / "ffmpeg.exe",
]

# Re-encode to H.264 + AAC in an MP4, which YouTube accepts.
MP4_OPTIONS = [
    "-c:v", "libx264", "-preset", "medium", "-crf", "20",
    "-c:a", "aac", "-b:a", "192k",
    "-movflags", "+faststart",
]


def find_ffmpeg() -> str | None:
    for location in KNOWN_LOCATIONS:
        if location.exists():
            return str(location)
    return shutil.which("ffmpeg")


def _run(arguments: list[str]) -> None:
    ffmpeg = find_ffmpeg()
    if ffmpeg is None:
        raise RuntimeError("ffmpeg not found. Install it or put ffmpeg.exe in the 'bin' folder.")
    subprocess.run([ffmpeg, "-y", "-hide_banner", "-loglevel", "error", *arguments], check=True)


def cut_video(source: Path, destination: Path, start_seconds: float, end_seconds: float) -> None:
    """Keep only the part between start and end, re-encoded so that the cut is exact."""
    _run([
        "-ss", str(start_seconds),
        "-to", str(end_seconds),
        "-i", str(source),
        *MP4_OPTIONS,
        str(destination),
    ])


def export_for_youtube(source: Path, destination: Path) -> None:
    _run(["-i", str(source), *MP4_OPTIONS, str(destination)])
