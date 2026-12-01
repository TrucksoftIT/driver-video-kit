"""Two teaching aids for truck lessons: blind spot zones and a stopping distance bar.

blind_spots: clear red see-through zones around a vehicle: in front, behind, along the
driver's (left) side and along the passenger's (right) side. Each is a simple, even shape,
about one lane deep at the sides. The sizes are for illustration only, scaled to the vehicle;
they are not measurements. A side zone is one piece along the whole truck: its corners ride on
the cab or the trailer, so it bends with the truck with no step at the hitch. The renderer
clips the zones to the road (they never spill onto the verge).

stopping_distance: a bar that starts at the front of the vehicle and is exactly the given
number of metres long. There is no built-in formula: the number comes from the lesson.

Geometry is in metres. A zone corner is (part, x, y) in that part's own frame (centre at 0,
pointing along +x, +y to the vehicle's left). The renderer places the corners every frame.
"""
from __future__ import annotations

import math

from manim import Rectangle, VGroup, VMobject

from .articulation import HITCH_GAP, parts
from .shapes import vehicle_width

ZONE_OPACITY = 0.45
ZONE_STROKE = 2.5      # a solid outline in the zone colour
BAR_WIDTH = 0.6        # metres
TICK_WIDTH = 2.2       # metres: the cross bars at both ends
LANE = 3.5             # metres: a side zone is about one lane deep
SIDE_GAP = 0.3         # metres between the vehicle's side and a side zone

Corner = tuple[str, float, float]
Points = list[tuple[float, float]]


def _station(ps, u: float) -> tuple[str, float]:
    """The part and its own x for a point u metres behind the vehicle's front."""
    first = ps[0]
    if len(ps) == 1 or u <= first.length:
        return first.name, first.length / 2 - u
    second = ps[1]
    u2 = max(u - first.length - HITCH_GAP, 0.0)
    return second.name, second.length / 2 - u2


def _side(ps, u0: float, u1: float, y_in: float, y_out: float) -> list[Corner]:
    """A band beside the vehicle from u0 to u1 metres behind its front. Where it passes the
    hitch it gets corners on both parts, so it stays one piece when the truck bends."""
    us = [u0]
    if len(ps) == 2:
        us += [u for u in (ps[0].length, ps[0].length + HITCH_GAP) if u0 < u < u1]
    us.append(u1)
    inner = [(*_station(ps, u), y_in) for u in us]
    outer = [(*_station(ps, u), y_out) for u in reversed(us)]
    return [(name, x, y) for name, x, y in inner + outer]


def blind_spot_zones(vtype: str, length: float) -> list[tuple[str, list[Corner]]]:
    """(zone, corners) for the front, left, right and rear zones. Illustrative sizes."""
    ps = parts(vtype, length)
    W = vehicle_width(vtype)
    front, rear = ps[0], ps[-1]
    side = W / 2 + SIDE_GAP
    fx, fl = front.length / 2 + SIDE_GAP, max(3.0, 0.2 * length)
    rx, rl = -rear.length / 2 - SIDE_GAP, max(4.0, 0.35 * length)
    half = W / 2
    return [
        ("front", [(front.name, fx, -half), (front.name, fx + fl, -half),
                   (front.name, fx + fl, half), (front.name, fx, half)]),
        ("left", _side(ps, 0.15 * length, 0.6 * length, side, side + LANE)),
        ("right", _side(ps, 0.0, length, -side, -side - LANE)),
        ("rear", [(rear.name, rx, -half), (rear.name, rx - rl, -half),
                  (rear.name, rx - rl, half), (rear.name, rx, half)]),
    ]


def place_corners(corners: list[Corner], poses: dict[str, tuple[float, float, float]]) -> Points:
    """World positions (metres) of zone corners, given each part's pose x, y, heading."""
    out = []
    for name, lx, ly in corners:
        x, y, h = poses[name]
        c, s = math.cos(h), math.sin(h)
        out.append((x + lx * c - ly * s, y + lx * s + ly * c))
    return out


def clip_band(points: Points, lo: float, hi: float) -> Points:
    """The polygon cut to the band lo <= y <= hi (the road), by Sutherland-Hodgman."""
    def cut(pts, keep, edge):
        out = []
        for k, cur in enumerate(pts):
            prev = pts[k - 1]
            if keep(cur):
                if not keep(prev):
                    out.append(_cross(prev, cur, edge))
                out.append(cur)
            elif keep(prev):
                out.append(_cross(prev, cur, edge))
        return out
    pts = cut(points, lambda q: q[1] >= lo, lo)
    return cut(pts, lambda q: q[1] <= hi, hi) if pts else []


def _cross(a, b, y):
    t = (y - a[1]) / (b[1] - a[1])
    return (a[0] + (b[0] - a[0]) * t, y)


MIN_SHOWN = 0.25       # a zone cut down to less than this share of itself is hidden (no slivers)


def on_road(points: Points, lo: float, hi: float) -> Points:
    """The zone as shown: cut to the road, and hidden if only a sliver is left."""
    cut = clip_band(points, lo, hi)
    return cut if area(cut) >= MIN_SHOWN * area(points) else []


def area(points: Points) -> float:
    return abs(sum(x0 * y1 - x1 * y0 for (x0, y0), (x1, y1) in zip(points, points[1:] + points[:1]))) / 2


def stopping_bar(part_length: float, metres: float) -> tuple[float, float]:
    """Start and end of the bar along the front part, in metres from its centre."""
    start = part_length / 2
    return start, start + float(metres)


def zones_mobject(colour: str) -> VMobject:
    """An empty path styled as blind spot zones; the renderer fills in the outlines each frame."""
    flat = VMobject()
    flat.set_fill(colour, opacity=ZONE_OPACITY)
    flat.set_stroke(colour, width=ZONE_STROKE, opacity=1.0)
    return flat


def set_outlines(flat: VMobject, polygons: list[list[tuple[float, float, float]]]) -> VMobject:
    """Replace the path's outlines with these closed polygons (frame units)."""
    flat.clear_points()
    for poly in polygons:
        if len(poly) >= 3:
            flat.start_new_path(poly[0])
            flat.add_points_as_corners([*poly[1:], poly[0]])
    return flat


def bar_mobject(part_length: float, metres: float, colour: str, edge: str, scale: float) -> VGroup:
    """The stopping distance bar in the front part's frame, with a cross bar at each end."""
    x0, x1 = stopping_bar(part_length, metres)
    bar = Rectangle(width=(x1 - x0) * scale, height=BAR_WIDTH * scale)
    bar.move_to(((x0 + x1) / 2 * scale, 0.0, 0.0))
    ends = VMobject()
    for x in (x0, x1):
        t = Rectangle(width=0.25 * scale, height=TICK_WIDTH * scale).move_to((x * scale, 0.0, 0.0))
        ends.append_vectorized_mobject(t)
    group = VGroup(bar, ends)
    group.set_fill(colour, opacity=1.0)
    group.set_stroke(edge, width=1.2, opacity=0.8)
    group.bar = bar
    return group
