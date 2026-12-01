"""Shared callouts: caption card, pointer tag, highlight box, arrow, gap bracket, speed tag,
tick and cross. Every callout takes the Style and returns a Manim VGroup.

Positions are Manim frame units (the renderer turns metres into frame units). All text is
plain Manim Text in the format's font, never markup, so &, <, ', ₦ and % show as typed.
Colour names a format may set in style.toml (defaults in brackets): card (#FFFFFF),
card_text (#1B1F24), callout (#FFFFFF), highlight (#FFD23F), good (#2FA84F), bad (#D93A3A),
draft (#D93A3A), blind_spot (the bad colour), stopping (the callout colour).
"""
from __future__ import annotations

import json
import os
import tempfile
from functools import lru_cache
from pathlib import Path

import numpy as np
from manim import (BOLD, DOWN, LEFT, RIGHT, UP, Arrow, DashedVMobject, Line, Rectangle,
                   RoundedRectangle, Text, VGroup, VMobject)

from .errors import VidkitError
from .style import Style

CAPTION_SIZE = 40   # large enough to read on a phone
CAPTION_LINE_GAP = 0.12
TAG_SIZE = 22
PAD = 0.18
TAG_RISE = 0.75     # frame units between a tag's target and the bottom of its label
TAG_STEP = 0.55     # extra rise for each further tag on the same vehicle
MARK_RISE = 0.45    # frame units between a target and a tick or cross mark

DEFAULTS = {"card": "#FFFFFF", "card_text": "#1B1F24", "callout": "#FFFFFF", "highlight": "#FFD23F",
            "good": "#2FA84F", "bad": "#D93A3A", "draft": "#D93A3A"}
FALLBACK_ROLE = {"blind_spot": "bad", "stopping": "callout"}
HIGHLIGHT_TINT = 0.16   # the highlight box is filled with its own colour, this see-through


def colour(style: Style, name: str) -> str:
    if name not in style.colours and name in FALLBACK_ROLE:
        return colour(style, FALLBACK_ROLE[name])
    return style.colours.get(name, DEFAULTS.get(name, "#FFFFFF"))


SAMPLE = "Rag 123 WWW iii"
FALLBACK = "Sans"   # what Pango uses for a family it cannot find (no warning for this name)


def _sample_svg(family: str) -> bytes:
    """SAMPLE drawn by the text engine in this family, as svg bytes."""
    import manimpango

    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "sample.svg"
        manimpango.text2svg([manimpango.TextSetting(0, len(SAMPLE), family, "NORMAL", "NORMAL")],
                            24, 1, False, str(out), 0, 0, 400, 100, SAMPLE)
        return out.read_bytes()


def _cache_file() -> Path:
    """Where font check results are kept between runs (VIDKIT_CACHE_DIR, else the user's
    local app data or temp folder)."""
    base = os.environ.get("VIDKIT_CACHE_DIR") or os.environ.get("LOCALAPPDATA") or tempfile.gettempdir()
    return Path(base) / ("" if os.environ.get("VIDKIT_CACHE_DIR") else "vidkit") / "font-check.json"


def _font_key(path: str) -> str:
    st = os.stat(path)
    return f"{os.path.normcase(os.path.abspath(path))}|{st.st_mtime_ns}|{st.st_size}"


def _checked_family(path: str) -> str | None:
    """The family name of a font file that passed the check before (same path, time and size)."""
    try:
        return json.loads(_cache_file().read_text(encoding="utf-8")).get(_font_key(path))
    except (OSError, ValueError, AttributeError):
        return None


def _remember_family(path: str, family: str) -> None:
    f = _cache_file()
    try:
        try:
            data = json.loads(f.read_text(encoding="utf-8"))
            data = data if isinstance(data, dict) else {}
        except (OSError, ValueError):
            data = {}
        data[_font_key(path)] = family
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(json.dumps(data, indent=1), encoding="utf-8")
    except OSError:
        pass   # the cache only saves time; never fail a render over it


@lru_cache(maxsize=None)
def _register(path: str) -> str:
    import manimpango
    from PIL import ImageFont

    family = _checked_family(path)
    checked = family is not None
    if not checked:
        try:
            family = ImageFont.truetype(path, 12).getname()[0]
        except OSError as e:
            raise VidkitError(f"The font file {path} could not be read: {e}") from e
    if not manimpango.register_font(path):
        raise VidkitError(f"The font file {path} could not be loaded for text.")
    # On Windows, manimpango adds every registered font file to Pango's font map again on
    # each text call, which takes seconds each time. The font map keeps the font after the
    # first call, so draw one text now and then take the file off that list. PangoCairo's
    # default font map is per thread: render on the thread that first drew text. This first
    # draw (Pango loading its font map) is most of the start-up time and cannot be cached.
    ours = _sample_svg(family)
    same = os.path.normcase(os.path.abspath(path))
    for item in [f for f in manimpango.registered_fonts
                 if f.type == "win32" and os.path.normcase(os.path.abspath(f.path)) == same]:
        manimpango.registered_fonts.discard(item)
    if checked:
        return family
    # Guard: if the text engine silently fell back to its default font, say so. A font file
    # that passes is remembered (path, time and size), so later runs skip this check.
    if ours == _sample_svg(FALLBACK):
        raise VidkitError(f"The text engine could not find the font family '{family}' from the font "
                          f"file {path}. Check the file is a working TTF or OTF font.")
    _remember_family(path, family)
    return family


def font_family(style: Style) -> str:
    """Register the format's font file and return its family name."""
    path = Path(style.font_path)
    if not path.is_file():
        raise VidkitError(f"The font file {path} was not found. Check 'font' in style.toml.")
    return _register(str(path.resolve()))


def flatten(group: VMobject) -> VMobject:
    """One VMobject holding every outline of group. The renderer draws each Manim object
    separately on every frame, so one path per text (not one per letter) keeps renders quick."""
    parts = group.family_members_with_points()
    flat = VMobject()
    for part in parts:
        flat.append_vectorized_mobject(part)
    if parts:
        flat.match_style(parts[0], family=False)
    return flat


def label(text: str, style: Style, size: float = TAG_SIZE, fg: str | None = None,
          weight: str = BOLD) -> VMobject:
    """Plain text (never markup) in the format's font, as one path. original_text keeps the text."""
    # warn_missing_font=False: that check lists every system font on each call (seconds on
    # Windows). use_svg_cache=False: a cached svg may hold a fallback font from before the
    # format's font was registered.
    t = Text(str(text), font=font_family(style), font_size=size, weight=weight,
             color=fg or colour(style, "card_text"), warn_missing_font=False, use_svg_cache=False)
    flat = flatten(t)
    flat.original_text = t.original_text
    return flat


def _boxed(text: VMobject, style: Style, fill: str | None = None) -> VGroup:
    box = RoundedRectangle(corner_radius=0.08, width=text.width + 2 * PAD, height=text.height + 2 * PAD,
                           fill_color=fill or colour(style, "card"), fill_opacity=1,
                           stroke_color="#000000", stroke_width=1, stroke_opacity=0.25)
    text.move_to(box.get_center())
    group = VGroup(box, text)
    group.text_mobject = text
    return group


def _two_lines(text: str) -> tuple[str, str] | None:
    """Split text into two lines of about equal length, at a space."""
    words = str(text).split()
    if len(words) < 2:
        return None
    best = min(range(1, len(words)),
               key=lambda k: (max(len(" ".join(words[:k])), len(" ".join(words[k:]))), k))
    return " ".join(words[:best]), " ".join(words[best:])


def caption_card(text: str, style: Style, max_width: float | None = None) -> VGroup:
    """Cream card with bold dark text. The renderer puts it top left. If the card would be
    wider than max_width (frame units), the text goes on two lines, and only if that is still
    too wide is the card made smaller. card.lines says how many lines it has."""
    one = label(text, style, size=CAPTION_SIZE)
    card = _boxed(one, style)
    card.lines = 1
    if max_width is None or card.width <= max_width:
        return card
    split = _two_lines(text)
    if split is not None:
        rows = VGroup(*[label(t, style, size=CAPTION_SIZE) for t in split])
        rows.arrange(DOWN, aligned_edge=LEFT, buff=CAPTION_LINE_GAP)
        rows.original_text = one.original_text
        card = _boxed(rows, style)
        card.lines = 2
    if card.width > max_width:
        lines = card.lines
        card.scale_to_fit_width(max_width)
        card.lines = lines
    return card


def _p(point) -> np.ndarray:
    x, y = point[0], point[1]
    return np.array([float(x), float(y), 0.0])


def anchor_at(group: VGroup, target) -> VGroup:
    """Remember the point the callout belongs to, so the renderer can move it with a vehicle."""
    group.anchor = _p(target)
    return group


def pointer_tag(text: str, target: tuple[float, float], style: Style, rise: float = TAG_RISE) -> VGroup:
    """Small white tag above the target with a thin line down to it. A larger rise stacks
    a second tag above the first."""
    tip = _p(target)
    tag = _boxed(label(text, style), style)
    tag.next_to(tip + UP * rise, UP, buff=0)
    line = Line(tag.get_bottom(), tip + UP * 0.12, stroke_color=colour(style, "callout"), stroke_width=2)
    group = VGroup(line, tag)
    group.text_mobject = tag.text_mobject
    return anchor_at(group, target)


def highlight_box(rect: tuple[float, float, float, float], style: Style) -> VGroup:
    """A dashed outline with a light see-through tint of the same colour inside."""
    x0, y0, x1, y1 = rect
    tone = colour(style, "highlight")
    box = Rectangle(width=abs(x1 - x0), height=abs(y1 - y0), stroke_color=tone,
                    stroke_width=4).move_to(((x0 + x1) / 2, (y0 + y1) / 2, 0))
    tint = box.copy().set_stroke(width=0).set_fill(tone, opacity=HIGHLIGHT_TINT)
    dashes = flatten(DashedVMobject(box, num_dashes=max(12, int(box.width + box.height) * 6)))
    group = VGroup(tint, dashes)
    group.tint = tint
    return group


def arrow(start, end, style: Style) -> VGroup:
    a = Arrow(_p(start), _p(end), buff=0, stroke_width=6, max_tip_length_to_length_ratio=0.3,
              color=colour(style, "callout"))
    return anchor_at(VGroup(a), start)


def _bracket_lines(a, b, style: Style) -> VMobject:
    pa, pb = _p(a), _p(b)
    d = pb - pa
    n = np.array([-d[1], d[0], 0.0])
    norm = np.linalg.norm(n)
    n = n / norm * 0.15 if norm > 1e-9 else UP * 0.15
    line = VMobject(stroke_color=colour(style, "callout"), stroke_width=3)
    line.set_points_as_corners([pa - n, pa + n, pa, pb, pb + n, pb - n])
    return line


def gap_bracket(a, b, label_text: str, style: Style) -> VGroup:
    """A bracket from a to b with a label above its middle (a distance or a time gap)."""
    lines = _bracket_lines(a, b, style)
    tag = _boxed(label(label_text, style), style)
    tag.next_to(lines, UP, buff=0.1)
    group = VGroup(lines, tag)
    group.text_mobject = tag.text_mobject
    return group


def place_gap_bracket(group: VGroup, a, b, style: Style) -> None:
    """Move an existing gap bracket to new end points without rebuilding its text."""
    group[0].become(_bracket_lines(a, b, style))
    group[1].next_to(group[0], UP, buff=0.1)


def speed_tag(kmh: int, target, style: Style, rise: float = TAG_RISE) -> VGroup:
    return pointer_tag(f"{int(round(kmh))} km/h", target, style, rise)


def _mark(target, style: Style, name: str, shape: VMobject) -> VGroup:
    disc = RoundedRectangle(corner_radius=0.2, width=0.4, height=0.4, fill_color=colour(style, name),
                            fill_opacity=1, stroke_color="#FFFFFF", stroke_width=2)
    shape.move_to(disc.get_center())
    group = VGroup(disc, shape)
    group.move_to(_p(target) + UP * MARK_RISE)
    return anchor_at(group, target)


def tick(target, style: Style) -> VGroup:
    v = VMobject(stroke_color="#FFFFFF", stroke_width=5)
    v.set_points_as_corners([LEFT * 0.1 + UP * 0.01, DOWN * 0.08, RIGHT * 0.12 + UP * 0.1])
    return _mark(target, style, "good", v)


def cross(target, style: Style) -> VGroup:
    s = 0.09
    x = VGroup(Line((-s, -s, 0), (s, s, 0)), Line((-s, s, 0), (s, -s, 0)))
    x.set_stroke("#FFFFFF", width=5)
    return _mark(target, style, "bad", x)


def draft_label(style: Style) -> VGroup:
    return _boxed(label("DRAFT", style, size=TAG_SIZE, fg="#FFFFFF"), style, fill=colour(style, "draft"))
