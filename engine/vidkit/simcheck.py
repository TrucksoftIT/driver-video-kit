"""A quick movement check: does every merge, lane change and exit finish in time?

It builds estimated timelines for English and Pidgin (the silent engine's line lengths: about
2.3 words a second, at least 0.6 s a line, with the style's gap between lines), runs the
simulation on each, and warns about any vehicle whose sideways move never finishes by the
end. It simulates at CHECK_FPS (10 steps a second, not the video's 30) so a 2-minute lesson
checks in a second or two. Real voices and the full frame rate give slightly different times,
so these are warnings, not problems: they never stop a check or a render.
"""
from __future__ import annotations

from pathlib import Path

from .checker import Problem
from .errors import VidkitError
from .motion import simulate
from .scene import Scene
from .script import Script
from .style import Style
from .timing import Timeline, build_timeline

WORDS_PER_S = 2.3
MIN_LINE_S = 0.6
CHECK_FPS = 10
LANG_NAMES = {"en": "English", "pcm": "Pidgin"}
DOING = {"merge": ("merging", "merge"), "change_lane": ("changing lane", "lane change"),
         "exit": ("leaving by the exit", "exit")}


def estimate_timeline(script: Script, style: Style, lang: str = "en") -> Timeline:
    ids = [line.id for line in script.lines]
    durations = {line.id: max(MIN_LINE_S, len(str(getattr(line, lang)).split()) / WORDS_PER_S)
                 for line in script.lines}
    wavs = {lid: Path(f"{lid}.wav") for lid in ids}
    return build_timeline(lang, ids, wavs, durations, style.line_gap)


def check_motion(scene: Scene, script: Script, style: Style, kit) -> list[Problem]:
    """Warnings (as Problems) for moves that do not finish, in either language's timing."""
    unfinished: dict[tuple[str, str], list[str]] = {}
    out: list[Problem] = []
    for lang in ("en", "pcm"):
        try:
            traj = simulate(scene, kit, estimate_timeline(script, style, lang), min(style.fps, CHECK_FPS))
        except VidkitError as e:
            out.append(Problem(f"movement ({LANG_NAMES[lang]})", str(e)))
            continue
        for vid, task in traj.unfinished.items():
            unfinished.setdefault((vid, task), []).append(LANG_NAMES[lang])
    for (vid, task), langs in unfinished.items():
        doing, noun = DOING.get(task, (task, task))
        out.append(Problem(f"vehicle {vid}",
                           f"Never finished {doing} with the estimated {' and '.join(langs)} timing. "
                           f"Give the {noun} earlier in the script, slow the traffic, or allow more time."))
    return out
