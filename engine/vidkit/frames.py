"""Contact sheet: one still every few seconds, tiled into a single PNG for review."""
from __future__ import annotations

import argparse
import json
import math
import subprocess
import tempfile
from pathlib import Path

from .cli import add_command
from .errors import VidkitError
from .mux import run_ffmpeg
from .tools import require_tool

THUMB_W = 480
MAX_COLS = 4
GAP = 6


def video_seconds(video: Path) -> float:
    require_tool("ffprobe")
    result = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "json",
                             str(video)], capture_output=True, text=True, encoding="utf-8", errors="replace")
    try:
        return float(json.loads(result.stdout)["format"]["duration"])
    except (ValueError, KeyError, TypeError):
        raise VidkitError(f"Could not read the length of the video {video}.") from None


def contact_sheet(video: Path, out: Path, every_s: float = 2.0) -> Path:
    """Tile one still from the middle of every every_s seconds into one PNG."""
    from PIL import Image

    video, out = Path(video), Path(out)
    if not video.is_file():
        raise VidkitError(f"The video {video} was not found.")
    if not every_s > 0:
        raise VidkitError("The time between frames must be above 0 seconds.")
    first = min(every_s / 2, video_seconds(video) / 2)
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out.parent, prefix=".frames-") as tmp:
        run_ffmpeg(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-ss", f"{first:.3f}",
                    "-i", str(video), "-vf", f"fps=1/{every_s:g},scale={THUMB_W}:-2",
                    str(Path(tmp) / "still%04d.png")], "take still frames")
        stills = sorted(Path(tmp).glob("still*.png"))
        if not stills:
            raise VidkitError(f"ffmpeg took no still frames from {video}.")
        images = []
        for still in stills:
            with Image.open(still) as im:  # closed at once, so Windows can delete the temp folder
                images.append(im.convert("RGB"))
        try:
            w, h = images[0].size
            cols = min(len(images), MAX_COLS)
            rows = math.ceil(len(images) / cols)
            sheet = Image.new("RGB", (cols * (w + GAP) + GAP, rows * (h + GAP) + GAP), "white")
            for i, im in enumerate(images):
                sheet.paste(im, (GAP + (i % cols) * (w + GAP), GAP + (i // cols) * (h + GAP)))
            sheet.save(out)
        finally:
            for im in images:
                im.close()
    return out


def _setup(p: argparse.ArgumentParser) -> None:
    p.add_argument("video", type=Path)
    p.add_argument("--every", type=float, default=2.0, help="seconds between stills (default 2)")
    p.add_argument("--out", type=Path, default=None, help="where to save the sheet (default: next to the video)")


def _run(args: argparse.Namespace) -> int:
    video = Path(args.video)
    out = args.out or video.with_name(video.stem + ".frames.png")
    print(contact_sheet(video, out, args.every))
    return 0


add_command("frames", "Make a sheet of still frames from a video.", _setup, _run)
