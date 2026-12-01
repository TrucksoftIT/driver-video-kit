"""SRT subtitle file, one cue per script line."""
from __future__ import annotations

from pathlib import Path

from .errors import VidkitError
from .script import Script
from .timing import Timeline


def _stamp(sec: float) -> str:
    ms = round(sec * 1000)
    h, ms = divmod(ms, 3_600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def write_srt(timeline: Timeline, script: Script, path: Path) -> None:
    text = {ln.id: getattr(ln, timeline.lang) for ln in script.lines}
    cues = []
    for i, lt in enumerate(timeline.lines, 1):
        if lt.id not in text:
            raise VidkitError(f"Line {lt.id} is not in the script.")
        cues.append(f"{i}\n{_stamp(lt.start)} --> {_stamp(lt.end)}\n{text[lt.id]}\n")
    Path(path).write_bytes("\n".join(cues).encode("utf-8"))
