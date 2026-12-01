"""Test kit: two layouts, one vehicle type, all movement actions.

Units are metres. x runs to the right, y up. Traffic travels left to right and keeps
right, so the travel lanes sit below the road centre line (y = 0). Lane 1 is nearest
the verge (lowest y).
"""
from __future__ import annotations

from types import SimpleNamespace

from vidkit.geometry import Path2D

LANE_W = 3.5
ROAD_LEN = 300.0


def _lane_y(lanes: int, k: int) -> float:
    return -(lanes - k + 0.5) * LANE_W


DRAW_X = (-400.0, 700.0)  # tarmac runs well past both ends of the paths
VERGE = 200.0             # metres of verge drawn above and below the road


def _colour(style, name: str, default: str) -> str:
    return style.colours.get(name, default)


def _road(style, lanes: int):
    """Grey tarmac for the travel lanes, solid edge lines, dashed lines between lanes,
    green verges. Drawn in metres; the renderer scales it to the frame."""
    from manim import Rectangle, VGroup

    x0, x1 = DRAW_X
    length, mid = x1 - x0, (x0 + x1) / 2
    road_w = lanes * LANE_W
    green, grey = _colour(style, "verge", "#5E8C3E"), _colour(style, "road", "#3A3F47")
    white = _colour(style, "line", "#FFFFFF")

    def box(cx, cy, w, h, colour):
        return Rectangle(width=w, height=h, fill_color=colour, fill_opacity=1, stroke_width=0).move_to((cx, cy, 0))

    parts = [box(mid, VERGE / 2, length, VERGE, green),
             box(mid, -road_w - VERGE / 2, length, VERGE, green),
             box(mid, -road_w / 2, length, road_w, grey)]
    for y in (0.0, -road_w):
        parts.append(box(mid, y + (-0.3 if y == 0 else 0.3), length, 0.25, white))
    for k in range(1, lanes):
        y, x = -k * LANE_W, x0
        while x < x1:
            parts.append(box(x + 1.5, y, 3.0, 0.25, white))
            x += 9.0
    return VGroup(*parts)


def _strip(points, width: float, colour: str):
    """A filled band of the given width along a polyline (for the slip road)."""
    import math

    from manim import Polygon

    left, right = [], []
    for i, (x, y) in enumerate(points):
        a = points[max(i - 1, 0)]
        b = points[min(i + 1, len(points) - 1)]
        ang = math.atan2(b[1] - a[1], b[0] - a[0])
        nx, ny = -math.sin(ang) * width / 2, math.cos(ang) * width / 2
        left.append((x + nx, y + ny, 0))
        right.append((x - nx, y - ny, 0))
    return Polygon(*left, *reversed(right), fill_color=colour, fill_opacity=1, stroke_width=0)


def _lanes(lanes: int) -> dict[str, Path2D]:
    return {f"lane_{k}": Path2D([(0.0, _lane_y(lanes, k)), (ROAD_LEN, _lane_y(lanes, k))])
            for k in range(1, lanes + 1)}


class _Straight:
    lane_counts = {2, 3, 4}
    starts = {"left_edge"}
    highlights = {"middle": (40.0, -7.0, 70.0, 0.0)}

    def lane_paths(self, lanes: int):
        return _lanes(lanes)

    def view(self, lanes: int):
        """Camera: (x centre, y centre, width) in metres."""
        return (55.0, -lanes * LANE_W / 2, 120.0)

    def draw(self, style, lanes: int):
        return _road(style, lanes)


class _StraightWithSlip:
    """Straight road plus a slip road that runs below lane 1 and joins it.

    The slip road comes in at an angle from x 0 to 100, then runs beside lane 1
    (one lane width below it) until it ends at x 180. Merging is allowed from x 120.
    """
    lane_counts = {2, 3, 4}
    starts = {"left_edge", "slip_road"}
    highlights = {"merge_zone": (120.0, -17.5, 180.0, -3.5)}

    def lane_paths(self, lanes: int):
        paths = _lanes(lanes)
        y1 = _lane_y(lanes, 1)
        paths["slip_road"] = Path2D([(0.0, y1 - 3 * LANE_W), (100.0, y1 - LANE_W), (180.0, y1 - LANE_W)])
        return paths

    def draw(self, style, lanes: int):
        y1 = _lane_y(lanes, 1)
        pts = [(-100.0, y1 - 5 * LANE_W), (0.0, y1 - 3 * LANE_W), (100.0, y1 - LANE_W), (180.0, y1 - LANE_W)]
        road = _road(style, lanes)
        road.add(_strip(pts, LANE_W, _colour(style, "road", "#3A3F47")))
        return road


KIT = SimpleNamespace(
    layouts={"straight": _Straight(), "straight_with_slip": _StraightWithSlip()},
    vehicle_types={"car": 4.5},
    actions={"cruise", "follow", "brake", "stop", "change_lane", "merge", "exit"},
    extras={"arrow", "gap_bracket", "speed_tag", "tick", "cross", "blind_spots", "stopping_distance"},
)
