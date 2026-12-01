"""Static checks on a scene list. The length rule lives elsewhere.

`vidkit check` runs these, then (if they pass) the movement check in simcheck.py, whose
findings are printed as warnings and never change the exit code. The scene loader already
refuses a traffic item whose `courtesy` is not on or off.
"""
from __future__ import annotations

import argparse
import math
from dataclasses import dataclass
from pathlib import Path

from .cli import add_command
from .errors import VidkitError
from .kit import Kit, load_kit
from .scene import Scene, load_scene
from .script import Script, load_script
from .style import Style, load_style

LANGS = ("en", "pcm")
NEEDS_ON = ("blind_spots", "stopping_distance")   # extras with no default vehicle


@dataclass(frozen=True)
class Problem:
    where: str
    message: str


def _words(text) -> int:
    return len(str(text).split())


def _bilingual(value, what: str, where: str, out: list[Problem]) -> dict | None:
    """Return value if it has non-empty en and pcm; otherwise record problems."""
    if not isinstance(value, dict):
        out.append(Problem(where, f"The {what} needs both en and pcm text."))
        return None
    ok = True
    for lang in LANGS:
        if not str(value.get(lang) or "").strip():
            out.append(Problem(where, f"The {what} is missing {lang} text."))
            ok = False
    return value if ok else None


def check_scene(scene: Scene, script: Script, style: Style, kit: Kit) -> list[Problem]:
    out: list[Problem] = []

    def add(where: str, msg: str) -> None:
        out.append(Problem(where, msg))

    layout = kit.layouts.get(scene.layout)
    if layout is None:
        add("scene", f"The layout '{scene.layout}' is not in the kit. Choose one of: {', '.join(sorted(kit.layouts))}.")
    elif scene.lanes not in layout.lane_counts:
        add("scene", f"The layout '{scene.layout}' cannot have {scene.lanes} lanes. "
                     f"Use one of: {', '.join(str(n) for n in sorted(layout.lane_counts))}.")

    heroes = [v for v in scene.vehicles if v.id == "hero"]
    if len(heroes) != 1:
        add("scene", f"The scene needs exactly one hero vehicle (id: hero). Found {len(heroes)}.")

    ids = {v.id for v in scene.vehicles}
    seen: set[str] = set()
    for v in scene.vehicles:
        if v.id in seen:
            continue
        seen.add(v.id)
        if sum(1 for o in scene.vehicles if o.id == v.id) > 1:
            add(f"vehicle {v.id}", f"Two vehicles share the id '{v.id}'. Give each vehicle its own id.")
    for v in scene.vehicles:
        w = f"vehicle {v.id}"
        if v.type not in kit.vehicle_types:
            add(w, f"The vehicle type '{v.type}' is not in the kit.")
        if layout is not None and v.start not in layout.starts:
            add(w, f"The start '{v.start}' is not in layout '{scene.layout}'.")
        if v.colour not in style.colours:
            add(w, f"The colour '{v.colour}' is not in style.toml.")

    line_ids = {line.id for line in script.lines}
    for n, beat in enumerate(scene.beats, 1):
        w = f"beat {n} ({beat.line})"
        if beat.line not in line_ids:
            add(w, f"The line '{beat.line}' is not in the script.")
        for a in beat.actions:
            if a.get("do") not in kit.actions:
                add(w, f"The action '{a.get('do')}' is not in the kit.")
            if a.get("vehicle") not in ids:
                add(w, f"The action uses the vehicle '{a.get('vehicle')}', which is not in the scene.")
        if beat.caption is not None:
            if style.max_captions < 1:
                add(w, "Captions are not allowed by style.toml.")
            cap = _bilingual(beat.caption, "caption", w, out)
            if cap:
                for lang in LANGS:
                    limit = style.caption_max_words[lang]
                    if _words(cap[lang]) > limit:
                        add(w, f"The {lang} caption has {_words(cap[lang])} words. The limit is {limit} words.")
        if len(beat.tags) > style.max_tags:
            add(w, f"This beat has {len(beat.tags)} tags. The limit is {style.max_tags} tags at once.")
        for t in beat.tags:
            if t.get("on") not in ids:
                add(w, f"The tag is on the vehicle '{t.get('on')}', which is not in the scene.")
            text = _bilingual(t.get("text"), "tag", w, out)
            if text:
                for lang in LANGS:
                    limit = style.tag_max_words[lang]
                    if _words(text[lang]) > limit:
                        add(w, f"The {lang} tag has {_words(text[lang])} words. The limit is {limit} words.")
        if beat.highlight is not None:
            if style.max_highlights < 1:
                add(w, "Highlights are not allowed by style.toml.")
            if layout is not None and beat.highlight not in layout.highlights:
                add(w, f"The highlight '{beat.highlight}' is not in layout '{scene.layout}'.")
        for e in beat.extras:
            if e.get("type") not in kit.extras:
                add(w, f"The extra '{e.get('type')}' is not in the kit.")
            for key in ("on", "a", "b"):
                if key in e and str(e[key]) not in ids:
                    add(w, f"The {e.get('type')} uses the vehicle '{e[key]}', which is not in the scene.")
            for key in ("text", "label"):
                if key in e:
                    _bilingual(e[key], f"{e['type']} {key}", w, out)
            _check_truck_aid(e, w, out)
    return out


def _check_truck_aid(e: dict, where: str, out: list[Problem]) -> None:
    kind = e.get("type")
    if kind in NEEDS_ON and "on" not in e:
        out.append(Problem(where, f"The {kind} needs 'on': the id of the vehicle it belongs to."))
    if kind != "stopping_distance":
        return
    if "metres" not in e:
        out.append(Problem(where, "The stopping_distance needs 'metres': the distance from the lesson content."))
    else:
        m = e["metres"]
        if isinstance(m, bool) or not isinstance(m, (int, float)) or not math.isfinite(m) or m <= 0:
            out.append(Problem(where, f"The stopping_distance 'metres' must be a number above 0, not '{m}'."))
    if "label" not in e:
        out.append(Problem(where, "The stopping_distance needs a label with en and pcm text."))


def _setup(p: argparse.ArgumentParser) -> None:
    p.add_argument("lesson_dir", type=Path)
    p.add_argument("--format", dest="format_dir", type=Path, required=True)


def _run(args: argparse.Namespace) -> int:
    lesson = Path(args.lesson_dir)
    for name in ("script.md", "scene.yaml"):
        if not (lesson / name).is_file():
            raise VidkitError(f"No {name} found in {lesson}.")
    style = load_style(args.format_dir)
    scene, script, kit = load_scene(lesson / "scene.yaml"), load_script(lesson / "script.md"), load_kit(args.format_dir)
    problems = check_scene(scene, script, style, kit)
    for p in problems:
        print(f"{p.where}: {p.message}")
    if problems:
        return 1
    from .simcheck import check_motion  # imports the simulation only when the scene is sound
    for w in check_motion(scene, script, style, kit):
        print(f"Warning: {w.where}: {w.message}")
    return 0


add_command("check", "Check a lesson's scene list.", _setup, _run)
