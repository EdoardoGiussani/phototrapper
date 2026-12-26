# Phototrapper

Small desktop app to manage the videos of a photo trap (camera trap):
import them from the SD card, label them, cut them and export them for YouTube.

## Setup

1. Install [uv](https://docs.astral.sh/uv/) (it also installs Python if needed).
2. Install the dependencies:

   uv sync

3. Install ffmpeg (needed for cutting and exporting). Either:
   - run `winget install Gyan.FFmpeg` and restart the terminal, or
   - download a build from <https://www.gyan.dev/ffmpeg/builds/> and copy
     `ffmpeg.exe` into a `bin` folder next to `main.py`.

## Run

    uv run phototrapper

(or `uv run main.py`)

On the first run you are asked for the **library folder**: the place where all
videos are stored. It is remembered in `~/.phototrapper.json`.

## How it works

- **Import from SD card**: choose the SD card drive; every video found in it is
  copied into `<library>/videos` with the label `new`. The recording date is added to the
  name (e.g. `2026-09-17_083012_IMG_0001.MP4`). Videos already in the library are skipped.
- **Play**: select a video to play it. Click the video or press the spacebar to pause and
  resume (in a text field, the spacebar types a space). Click or drag on the bar to move
  to another point.
- **Labels**: select a video, type a label (e.g. `fox`, `night`) and press Enter.
  Labels are saved in `<library>/library.json`. The filter box searches names and labels.
- **Cut**: drag the two handles on the bar to choose the part to keep (or type the start
  and end, or click "Use current time"), then "Cut". Play shows only
  the chosen part. A new video named
  `<name>_cut_<start>-<end>s.mp4` (times in seconds) is added to the library, with the same
  labels. The original video is kept.
- **Export for YouTube**: re-encodes the selected video to an MP4 (H.264/AAC)
  wherever you choose. Upload it to YouTube manually.

## Code layout

- `pyproject.toml` - project definition and dependencies (managed with uv)
- `main.py` - starts the app
- `phototrapper/main_window.py` - the window (player, labels, cut, export)
- `phototrapper/trim_slider.py` - the bar with the position and the two cut handles
- `phototrapper/library.py` - video folder + labels JSON, import from SD card
- `phototrapper/ffmpeg_tools.py` - cut and export using ffmpeg
- `phototrapper/settings.py` - remembers the library folder
