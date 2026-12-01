"""Joins the silent video with the voice (and optional music) into an H.264 + AAC MP4.

Two ffmpeg runs, each with an argument list (never a shell string):
1. the line wavs, joined with the silences from the timeline, loudness-normalised to -16 LUFS;
2. the video plus that voice track, with the music mixed in under it when the style has music.
"""
from __future__ import annotations

import os
import subprocess
from pathlib import Path

from .errors import VidkitError
from .style import Style
from .timing import Timeline
from .tools import require_tool

RATE = 48000


def _silence(label: str, seconds: float) -> str:
    # atrim reads a duration of 0 as "no limit", so never ask for less than a millisecond.
    return (f"anullsrc=r={RATE}:cl=mono,atrim=duration={max(seconds, 0.001):.4f},"
            f"aformat=sample_fmts=s16:channel_layouts=mono[{label}]")


def build_voice_args(timeline: Timeline, out_wav: Path) -> list[str]:
    if not timeline.lines:
        raise VidkitError("The timeline has no spoken lines.")
    args = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error"]
    parts, chain, t = [], [], 0.0
    for i, lt in enumerate(timeline.lines):
        args += ["-i", str(lt.wav)]
        parts.append(_silence(f"s{i}", lt.start - t))
        parts.append(f"[{i}:a]aresample={RATE},aformat=sample_fmts=s16:channel_layouts=mono[l{i}]")
        chain += [f"[s{i}]", f"[l{i}]"]
        t = lt.end
    parts.append(_silence("tail", timeline.total - t))
    chain.append("[tail]")
    parts.append(f"{''.join(chain)}concat=n={len(chain)}:v=0:a=1,loudnorm=I=-16:TP=-1.5:LRA=11,"
                 f"aresample={RATE}[voice]")
    return args + ["-filter_complex", ";".join(parts), "-map", "[voice]", "-ac", "1",
                   "-c:a", "pcm_s16le", str(out_wav)]


def build_mux_args(video: Path, voice_wav: Path, timeline: Timeline, style: Style, out: Path) -> list[str]:
    args = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", str(video), "-i", str(voice_wav)]
    graph = ["[0:v]tpad=stop_mode=clone:stop_duration=2[v]"]
    if style.music_path is not None:
        args += ["-stream_loop", "-1", "-i", str(style.music_path)]
        graph.append(f"[2:a]volume={style.music_volume_db:g}dB[music]")
        graph.append("[1:a][music]amix=inputs=2:duration=first:normalize=0[a]")
        audio = "[a]"
    else:
        audio = "1:a"
    return args + ["-filter_complex", ";".join(graph), "-map", "[v]", "-map", audio,
                   "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p",
                   "-c:a", "aac", "-b:a", "160k", "-t", f"{timeline.total:.3f}",
                   "-movflags", "+faststart", str(out)]


def run_ffmpeg(args: list[str], what: str) -> None:
    require_tool("ffmpeg")
    result = subprocess.run(args, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if result.returncode != 0:
        tail = " ".join(result.stderr.strip().splitlines()[-3:])
        raise VidkitError(f"ffmpeg could not {what}. {tail}".strip())


def mux(video: Path, timeline: Timeline, style: Style, out: Path) -> None:
    out = Path(out)
    if style.music_path is not None and not Path(style.music_path).is_file():
        raise VidkitError(f"The music file {style.music_path} was not found. Check 'music' in style.toml.")
    voice = out.with_name(out.stem + ".voice.wav")
    part = out.with_name(out.stem + ".part.mp4")
    try:
        run_ffmpeg(build_voice_args(timeline, voice), "join the voice lines")
        run_ffmpeg(build_mux_args(video, voice, timeline, style, part), "join the video and the audio")
        os.replace(part, out)
    finally:
        for f in (voice, part):
            if f.exists():
                f.unlink()
