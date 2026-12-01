"""Format maker helper: study a reference video the user saved locally.

Writes frames (one a second plus one at each cut), a contact sheet, the cut times and the
main colours. Colours are measured. Positions, sizes and pacing are for a person to estimate.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
from pathlib import Path

from .cli import add_command
from .errors import VidkitError
from .frames import contact_sheet
from .mux import run_ffmpeg
from .tools import require_tool

MOSAIC_W = 96        # each sampled frame is shrunk to this width before the palette is taken
MOSAIC_MAX = 240     # most frames used for the palette


def _probe(video: Path) -> dict:
    require_tool("ffprobe")
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                        "stream=width,height:format=duration", "-of", "json", str(video)],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    try:
        info = json.loads(r.stdout)
        return {"duration": float(info["format"]["duration"]),
                "width": int(info["streams"][0]["width"]), "height": int(info["streams"][0]["height"])}
    except (ValueError, KeyError, IndexError, TypeError):
        raise VidkitError(f"Could not read the video {video}. Is it a real video file?") from None


def _cuts(video: Path, threshold: float) -> list[float]:
    require_tool("ffmpeg")
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(video), "-an", "-vf",
                        f"select='gt(scene,{threshold})',showinfo", "-f", "null", "-"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0:
        tail = " ".join(r.stderr.strip().splitlines()[-3:])
        raise VidkitError(f"ffmpeg could not look for cuts. {tail}".strip())
    return [round(float(m), 3) for m in re.findall(r"pts_time:([0-9.]+)", r.stderr)]


def _palette(frames: list[Path]) -> list[dict]:
    from PIL import Image

    step = max(1, -(-len(frames) // MOSAIC_MAX))
    thumbs = []
    for path in frames[::step]:
        with Image.open(path) as im:
            rgb = im.convert("RGB")
            thumbs.append(rgb.resize((MOSAIC_W, max(1, round(MOSAIC_W * rgb.height / rgb.width)))))
    th = max(t.height for t in thumbs)
    mosaic = Image.new("RGB", (MOSAIC_W, th * len(thumbs)))
    for i, t in enumerate(thumbs):
        mosaic.paste(t, (0, i * th))
    small = mosaic.quantize(8, method=Image.Quantize.MEDIANCUT)
    palette = small.getpalette()
    counts = small.getcolors(maxcolors=256) or []
    total = sum(n for n, _ in counts) or 1
    rows = [{"hex": "#%02x%02x%02x" % tuple(palette[i * 3:i * 3 + 3]), "share": round(n / total, 4)}
            for n, i in counts]
    return sorted(rows, key=lambda r: -r["share"])


def _frame_name(t: float, cut: bool = False) -> str:
    """Frames are named by time so a sorted list is in time order: t_0012.40_cut.png, t_0012.00.png."""
    return f"t_{t:07.2f}{'_cut' if cut else ''}.png"


def _frame_time(path: Path) -> float:
    return float(path.name.split("_")[1].removesuffix(".png"))


def pick_frames(frames_dir: Path, count: int) -> list[Path]:
    """Up to count frames from a measure frames folder, evenly spread, in time order."""
    frames = sorted(Path(frames_dir).glob("t_*.png"), key=lambda p: (_frame_time(p), p.name))
    return _even(frames, count)


def measure(video: Path, out_dir: Path, scene_threshold: float = 0.3, max_cuts: int = 60) -> dict:
    video, out_dir = Path(video), Path(out_dir)
    if not video.is_file():
        raise VidkitError(f"The video {video} was not found.")
    info = _probe(video)
    cuts = _cuts(video, scene_threshold)
    frames_dir = out_dir / "frames"
    frames_dir.mkdir(parents=True, exist_ok=True)
    for old in frames_dir.glob("*.png"):
        old.unlink()
    run_ffmpeg(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", str(video), "-vf", "fps=1",
                str(frames_dir / "sec_%04d.png")], "take a frame every second")
    for path in sorted(frames_dir.glob("sec_*.png")):  # fps=1 puts frame n at second n - 1
        path.rename(frames_dir / _frame_name(int(path.stem.split("_")[1]) - 1))
    skipped = max(0, len(cuts) - max_cuts)
    for t in cuts[:max_cuts]:  # the earliest cuts are kept
        run_ffmpeg(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-ss", f"{t:.3f}", "-i", str(video),
                    "-frames:v", "1", str(frames_dir / _frame_name(t, cut=True))], "take a frame at a cut")
    frames = sorted(frames_dir.glob("t_*.png"))
    if not frames:
        raise VidkitError(f"ffmpeg took no frames from {video}.")
    contact_sheet(video, out_dir / "sheet.png", every_s=max(1.0, round(info["duration"] / 16, 1)))
    result = {**info, "cuts": cuts, "cuts_skipped": skipped, "palette": _palette(frames)}
    (out_dir / "measure.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    return result


def side_by_side(ref_frames: list[Path], pilot_frames: list[Path], out: Path) -> Path:
    """Reference frames in the top row, pilot frames in the bottom row, one column per pair."""
    from PIL import Image, ImageDraw

    out = Path(out)
    ref_frames, pilot_frames = [Path(p) for p in ref_frames], [Path(p) for p in pilot_frames]
    if not ref_frames or not pilot_frames:
        raise VidkitError("Give at least one reference frame and one pilot frame.")
    thumb_w, gap, label_h = 320, 8, 22
    cols = max(len(ref_frames), len(pilot_frames))

    def load(path: Path):
        with Image.open(path) as im:
            rgb = im.convert("RGB")
        return rgb.resize((thumb_w, max(1, round(thumb_w * rgb.height / rgb.width))))

    rows = [("Reference", [load(p) for p in ref_frames]), ("Pilot", [load(p) for p in pilot_frames])]
    row_h = [max(t.height for t in thumbs) for _, thumbs in rows]
    sheet = Image.new("RGB", (cols * (thumb_w + gap) + gap, sum(row_h) + 2 * (label_h + gap) + gap), "white")
    draw = ImageDraw.Draw(sheet)
    y = gap
    for (label, thumbs), h in zip(rows, row_h):
        draw.text((gap, y + 4), label, fill="black")
        y += label_h
        for i, t in enumerate(thumbs):
            sheet.paste(t, (gap + i * (thumb_w + gap), y))
        y += h + gap
    out.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out)
    return out


def _even(paths: list[Path], n: int) -> list[Path]:
    if len(paths) <= n or n < 2:
        return paths[:max(n, 1)]
    return [paths[round(i * (len(paths) - 1) / (n - 1))] for i in range(n)]


def _setup(p: argparse.ArgumentParser) -> None:
    p.add_argument("video", type=Path)
    p.add_argument("--out", type=Path, required=True, help="folder for frames, sheet.png and measure.json")
    p.add_argument("--threshold", type=float, default=0.3, help="scene change level for cuts (default 0.3)")
    p.add_argument("--max-cuts", type=int, default=60, help="most cut frames to save (default 60, earliest kept)")


def _run(args: argparse.Namespace) -> int:
    result = measure(args.video, args.out, args.threshold, args.max_cuts)
    print(json.dumps(result, indent=2))
    if result["cuts_skipped"]:
        print(f"Found {len(result['cuts'])} cuts. Saved frames for the first {args.max_cuts} and "
              f"skipped {result['cuts_skipped']} cuts (raise --max-cuts to keep more).")
    return 0


def _setup_compare(p: argparse.ArgumentParser) -> None:
    p.add_argument("reference_frames", type=Path, help="frames folder from vidkit measure on the reference")
    p.add_argument("pilot_frames", type=Path, help="frames folder from vidkit measure on the pilot")
    p.add_argument("--out", type=Path, required=True, help="where to save the side-by-side PNG")
    p.add_argument("--count", type=int, default=6, help="frames per row (default 6)")


def _run_compare(args: argparse.Namespace) -> int:
    ref = pick_frames(args.reference_frames, args.count)
    pilot = pick_frames(args.pilot_frames, args.count)
    print(side_by_side(ref, pilot, args.out))
    return 0


add_command("measure", "Study a reference video: frames, cut times and main colours.", _setup, _run)
add_command("compare", "Side-by-side sheet of reference and pilot frames.", _setup_compare, _run_compare)
