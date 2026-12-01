"""Timeline from per-line audio lengths, beat times, and the length check."""
from __future__ import annotations

import math
from dataclasses import dataclass
from pathlib import Path

from .checker import Problem
from .errors import VidkitError
from .scene import Beat
from .style import Style


@dataclass(frozen=True)
class LineTime:
    id: str
    start: float
    end: float
    wav: Path


@dataclass(frozen=True)
class Timeline:
    lang: str
    lines: list[LineTime]
    total: float


def build_timeline(lang: str, line_ids: list[str], wavs: dict[str, Path],
                   durations: dict[str, float], gap: float,
                   lead_in: float = 0.5, tail: float = 1.0) -> Timeline:
    lines: list[LineTime] = []
    t = lead_in
    for lid in line_ids:
        if lid not in durations:
            raise VidkitError(f"Line {lid} has no audio length in {lang}.")
        if lid not in wavs:
            raise VidkitError(f"Line {lid} has no audio file in {lang}.")
        d = durations[lid]
        if not d > 0:
            raise VidkitError(f"Line {lid} has an audio length that is not positive in {lang}.")
        lines.append(LineTime(lid, t, t + d, wavs[lid]))
        t += d + gap
    end = lines[-1].end if lines else lead_in
    return Timeline(lang, lines, end + tail)


def beat_start(timeline: Timeline, beat: Beat) -> float:
    for lt in timeline.lines:
        if lt.id == beat.line:
            return lt.start + beat.at
    raise VidkitError(f"Beat points at line {beat.line}, which is not in the {timeline.lang} timeline.")


def check_length(timeline: Timeline, style: Style, draft: bool = False) -> list[Problem]:
    """Length rules. A draft skips only the minimum; the maximum and hard cap still apply."""
    total, lang = timeline.total, timeline.lang
    up, down = math.ceil(total), math.floor(total)
    if total > style.length_cap:
        return [Problem(lang, f"The video is {up} seconds. That is over the hard cap of {style.length_cap:g} seconds.")]
    if total > style.length_max:
        return [Problem(lang, f"The video is too long: {up} seconds. The limit is {style.length_max:g} seconds.")]
    if total < style.length_min and not draft:
        return [Problem(lang, f"The video is too short: {down} seconds. The minimum is {style.length_min:g} seconds.")]
    return []
