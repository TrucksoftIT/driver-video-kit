"""Beat extras for the renderer, and the helper that moves a drawing with a vehicle part.

Extras (all optional fields have defaults unless marked needed):
  arrow:             on (vehicle, default hero), dx, dy (metres from the vehicle, default 20, 0), label
  gap_bracket:       a (vehicle, default hero), b (vehicle, needed), label
  speed_tag:         on (vehicle, default hero), kmh (default: the vehicle's speed at the beat start)
  tick, cross:       on (vehicle, default hero) or at: [x, y] in metres
  blind_spots:       on (vehicle, needed), label
  stopping_distance: on (vehicle, needed), metres (needed, above 0), label (needed)
"""
from __future__ import annotations

import math

import numpy as np
from manim import VGroup

from . import callouts as co
from . import truck_aids as aids
from .errors import VidkitError
from .shapes import outline


def place(m, view, x: float, y: float, h: float) -> None:
    """Move a drawing made around its own origin (pointing along +x) to the pose x, y, h in
    metres. Shift and rotate about a remembered point: much cheaper than move_to each frame."""
    if abs(h - m.heading) > 1e-6:
        m.rotate(h - m.heading, about_point=m.centre)
        m.heading = h
    here = np.array(view.to_frame(x, y))
    m.shift(here - m.centre)
    m.centre = here


def posed(m):
    """Mark a drawing as sitting at the frame origin, pointing along +x."""
    m.heading, m.centre = 0.0, np.zeros(3)
    return m


def _text(value, lang: str) -> str:
    return str(value.get(lang, "")) if isinstance(value, dict) else str(value)


def _on(item: dict, default: str | None = "hero") -> str:
    """The vehicle a callout is on (the scene loader already turns YAML's True key into 'on')."""
    if "on" not in item:
        if default is None:
            raise VidkitError(f"a {item.get('type')} needs 'on': the vehicle it belongs to.")
        return default
    return str(item["on"])


def _local_to_frame(view, pose, lx: float, ly: float) -> np.ndarray:
    x, y, h = pose
    c, s = math.cos(h), math.sin(h)
    return np.array(view.to_frame(x + lx * c - ly * s, y + lx * s + ly * c))


def _track(scene, mob, point_at):
    """Keep mob's anchor on point_at(frame) as the video plays."""
    def update(m):
        here = point_at(scene.frame_of())
        m.shift(here - m.anchor)
        m.anchor = here
    mob.add_updater(update)
    return mob


def build(scene, e: dict, f: int):
    """The drawing for one extra on a beat that starts at frame f."""
    p, style, lang = scene.plan, scene.plan.style, scene.plan.lang
    kind = e["type"]
    if kind == "gap_bracket":
        a, b = str(e.get("a", "hero")), e.get("b")
        if b is None:
            raise VidkitError("a gap_bracket needs 'b': the second vehicle.")
        b = str(b)
        mob = co.gap_bracket(p.point(a, f), p.point(b, f), _text(e.get("label", ""), lang), style)
        mob.add_updater(lambda m: co.place_gap_bracket(
            m, p.point(a, scene.frame_of()), p.point(b, scene.frame_of()), style))
        return mob
    if kind == "blind_spots":
        return _blind_spots(scene, e, f)
    if kind == "stopping_distance":
        return _stopping_distance(scene, e, f)
    if "at" in e and kind in ("tick", "cross"):
        x, y = e["at"]
        return getattr(co, kind)(p.view.to_frame(float(x), float(y)), style)
    vid = _on(e)
    here = p.point(vid, f)
    if kind == "speed_tag":
        kmh = e.get("kmh")
        kmh = p.kmh(vid, f) if kmh is None else float(kmh)
        return scene.follow(co.speed_tag(kmh, here, style, scene.rise(vid)), vid)
    if kind in ("tick", "cross"):
        return scene.follow(getattr(co, kind)(here, style), vid)
    if kind == "arrow":
        dx, dy = float(e.get("dx", 20.0)), float(e.get("dy", 0.0))
        end = here + np.array([dx, dy, 0.0]) * p.view.scale
        mob = co.arrow(here, end, style)
        if e.get("label"):
            tag = co.pointer_tag(_text(e["label"], lang), end, style)
            mob = co.anchor_at(VGroup(mob, tag), here)
        return scene.follow(mob, vid)
    raise VidkitError(f"the renderer does not know the extra '{kind}'.")


def _pose_updater(scene, arr):
    def update(m):
        x, y, h = arr[min(max(scene.frame_of(), 0), len(arr) - 1)]
        place(m, scene.plan.view, x, y, h)
    return update


def road_band(layout, lanes: int) -> tuple[float, float]:
    """The y range of the road's lanes (metres), where blind spot zones may show. A layout may
    give its own road_band(lanes); otherwise it is the lane paths plus half a lane each side."""
    if hasattr(layout, "road_band"):
        lo, hi = layout.road_band(lanes)
        return float(lo), float(hi)
    ys = sorted(path.points[0][1] for name, path in layout.lane_paths(lanes).items() if name.startswith("lane_"))
    if not ys:
        return -math.inf, math.inf
    gaps = [b - a for a, b in zip(ys, ys[1:]) if b - a > 1e-6]
    half = (min(gaps) if gaps else 3.5) / 2
    return ys[0] - half, ys[-1] + half


def _blind_spots(scene, e: dict, f: int):
    p, style, lang = scene.plan, scene.plan.style, scene.plan.lang
    vid = _on(e, None)
    arrs = {part.name: arr for part, arr in p.part_poses(vid)}
    zones = aids.blind_spot_zones(p.traj.types.get(vid, "car"), p.length(vid))
    lo, hi = road_band(p.layout, p.scene.lanes)

    def world(k: int) -> dict[str, list]:
        pose = {name: arr[min(max(k, 0), len(arr) - 1)] for name, arr in arrs.items()}
        return {zone: aids.on_road(aids.place_corners(corners, pose), lo, hi) for zone, corners in zones}

    def update(m):
        polys = [[p.view.to_frame(x, y) for x, y in pts] for pts in world(scene.frame_of()).values()]
        aids.set_outlines(m, polys)

    flat = aids.zones_mobject(co.colour(style, "blind_spot"))
    flat.add_updater(update)
    update(flat)
    group = VGroup(flat)
    if e.get("label"):
        def at(k: int) -> np.ndarray:
            shown = world(k)
            pts = shown["left"] if aids.area(shown["left"]) > 1.0 else max(shown.values(), key=aids.area)
            if not pts:
                x, y, _ = p.pos(vid, k)
                return np.array(p.view.to_frame(x, y))
            cx = sum(x for x, _ in pts) / len(pts)
            return np.array(p.view.to_frame(cx, max(y for _, y in pts)))
        tag = co.pointer_tag(_text(e["label"], lang), at(f), style, co.TAG_RISE * 0.5)
        group.add(_track(scene, tag, at))
    return group


def _stopping_distance(scene, e: dict, f: int):
    p, style, lang = scene.plan, scene.plan.style, scene.plan.lang
    vid = _on(e, None)
    metres = e.get("metres")
    if isinstance(metres, bool) or not isinstance(metres, (int, float)) or not math.isfinite(metres) or metres <= 0:
        raise VidkitError(f"a stopping_distance needs 'metres' above 0, not '{metres}'.")
    part, arr = p.part_poses(vid)[0]
    tone = co.colour(style, "stopping")
    bar = posed(aids.bar_mobject(part.length, float(metres), tone, outline(tone), p.view.scale))
    bar.add_updater(_pose_updater(scene, arr))
    group = VGroup(bar)
    group.metres = float(metres)
    if e.get("label"):
        x0, x1 = aids.stopping_bar(part.length, float(metres))
        at = lambda k: _local_to_frame(p.view, arr[min(max(k, 0), len(arr) - 1)], (x0 + x1) / 2, 0.0)  # noqa: E731
        tag = co.pointer_tag(_text(e["label"], lang), at(f), style, co.TAG_RISE * 0.6)
        group.add(_track(scene, tag, at))
    return group
