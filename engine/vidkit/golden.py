"""Golden frames: approved key frames of a format's sample lesson, checked after later changes.

The sample is a lesson folder at <format>/examples/sample. It is rendered as an English draft
with the silent voice, so the frames are the same every time. Frames sit at 25, 50 and 75
percent of the video.
"""
from __future__ import annotations

import argparse
import dataclasses
import tempfile
from pathlib import Path

from .checker import Problem
from .cli import add_command
from .errors import VidkitError
from .frames import video_seconds
from .mux import run_ffmpeg
from .style import load_style

PERCENTS = (25, 50, 75)


def _frame_name(percent: int) -> str:
    return f"frame_{percent}.png"


def _render_frames(format_dir: Path, work: Path) -> dict[str, Path]:
    from .pipeline import render_lesson

    sample = format_dir / "examples" / "sample"
    if not (sample / "scene.yaml").is_file() or not (sample / "script.md").is_file():
        raise VidkitError(f"No sample lesson found in {sample}. Add script.md and scene.yaml there.")
    style = load_style(format_dir)
    silent = {lang: {"engine": "silent", "speaker": "default"} for lang in style.voice}
    # A sample is short, so the length rules must not stop it.
    style = dataclasses.replace(style, voice=silent, length_min=0.0)
    video = render_lesson(sample, format_dir, ["en"], True, work / "out", style_override=style)[0]
    seconds = video_seconds(video)
    frames: dict[str, Path] = {}
    for percent in PERCENTS:
        name = _frame_name(percent)
        out = work / name
        run_ffmpeg(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-ss", f"{seconds * percent / 100:.3f}",
                    "-i", str(video), "-frames:v", "1", str(out)], f"take {name}")
        frames[name] = out
    return frames


def golden_save(format_dir: Path) -> None:
    format_dir = Path(format_dir)
    with tempfile.TemporaryDirectory(prefix="vidkit-golden-") as tmp:
        frames = _render_frames(format_dir, Path(tmp))
        golden = format_dir / "golden"
        golden.mkdir(parents=True, exist_ok=True)
        for name, path in frames.items():
            (golden / name).write_bytes(path.read_bytes())


def golden_check(format_dir: Path, tolerance: float = 0.02) -> list[Problem]:
    """Mean absolute pixel difference (0 to 1) per frame; above tolerance is a problem."""
    from PIL import Image, ImageChops, ImageStat

    format_dir = Path(format_dir)
    golden = format_dir / "golden"
    saved = [golden / _frame_name(p) for p in PERCENTS]
    if not all(p.is_file() for p in saved):
        return [Problem("golden", f"No golden frames in {golden}. Run: vidkit golden {format_dir} --save "
                                  "(only after a person has approved the look).")]
    problems: list[Problem] = []
    with tempfile.TemporaryDirectory(prefix="vidkit-golden-") as tmp:
        frames = _render_frames(format_dir, Path(tmp))
        for path in saved:
            with Image.open(path) as want, Image.open(frames[path.name]) as got:
                want, got = want.convert("RGB"), got.convert("RGB")
                if want.size != got.size:
                    problems.append(Problem(path.name, f"{path.name} has a different size: {got.size[0]}x{got.size[1]}, "
                                                       f"golden is {want.size[0]}x{want.size[1]}."))
                    continue
                diff = sum(ImageStat.Stat(ImageChops.difference(want, got)).mean) / 3 / 255
            if diff > tolerance:
                problems.append(Problem(path.name, f"{path.name} differs from the golden frame by "
                                                   f"{diff:.1%}. The limit is {tolerance:.1%}."))
    return problems


def _setup(p: argparse.ArgumentParser) -> None:
    p.add_argument("format_dir", type=Path)
    p.add_argument("--save", action="store_true",
                   help="save the current frames as the golden frames (only after a person approves the look)")
    p.add_argument("--tolerance", type=float, default=0.02, help="allowed difference, 0 to 1 (default 0.02)")


def _run(args: argparse.Namespace) -> int:
    if args.save:
        golden_save(args.format_dir)
        print(f"Saved golden frames in {Path(args.format_dir) / 'golden'}.")
        return 0
    problems = golden_check(args.format_dir, args.tolerance)
    if problems:
        raise VidkitError("Golden check failed. " + " ".join(f"{p.where}: {p.message}" for p in problems))
    print("Golden frames match.")
    return 0


add_command("golden", "Check (or save with --save) the approved key frames of a format.", _setup, _run)
