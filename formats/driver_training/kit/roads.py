"""Roads of the driver_training format, drawn top down.

Units are metres. x runs to the right, y up. Traffic travels left to right and keeps right,
so every travel lane sits below the centre line (y = 0) and lane 1 is the lowest one (next to
the verge). Lane 1 always sits in the same place and extra lanes are added above it. The
engine's highlight boxes are fixed (they get no lane count), so this keeps them right for
every lane count.

Layouts:
  straight_road                 a straight road
  straight_road_with_slip_road  join: a slip road curves in from below, runs beside lane 1
                                as an extra lane, then tapers into lane 1
  straight_road_with_exit_slip  leave: an extra lane opens beside lane 1, then curves away
                                below as the exit slip road

Paths follow vidkit.motion: lane_1 .. lane_n, slip_road (a dead end unless the vehicle
merges) and exit. Every path keeps going right (x grows), because the engine measures the
gaps between vehicles along x.
"""
from __future__ import annotations

import math
import random

from vidkit.geometry import Path2D

LANE_W = 3.5
EDGE_Y = -10.5                   # bottom edge of lane 1
AUX_Y = EDGE_Y - LANE_W / 2      # centre of the extra lane beside lane 1 (join or leave)
LANE_COUNTS = {2, 3}
SHOULDER = 0.6                   # tarmac outside the edge lines
LINE_W = 0.22
DASH, GAP = 1.6, 3.0             # lane lines
AUX_DASH, AUX_GAP = 1.0, 1.0     # the line between lane 1 and the extra lane
ROAD_END = 120.0                 # lane paths end here; background traffic fills back from it
DRAW_X = (-40.0, 120.0)          # tarmac runs past both sides of the view

# Camera: a fixed 16:9 window. 80 m wide puts a car at about 5.6% of the frame width and a
# 16.5 m articulated truck at about 20%, with room for a merge at highway speed.
VIEW_W = 80.0
VIEW_H = VIEW_W * 9 / 16
VIEW_CX = 34.0                   # x from -6 to 74: x = 0 (left_edge) sits just inside the left edge
SLIP_TOP = 7.0                   # slip layouts: the frame top, 7 m above the top of a 3-lane road
SLIP_CY = SLIP_TOP - VIEW_H / 2
OFF_Y = SLIP_CY - VIEW_H / 2 - 9.5   # slip roads start this far down, off screen

# Slip road bends: a 30 m arc between the road and a 45 degree approach (the join: 24 m and 50 degrees).
RADIUS = 30.0
ANGLE = 45.0
JOIN_RADIUS = 24.0               # the join bends a little tighter and steeper, so its curve shows
JOIN_ANGLE = 50.0                # on screen at the left while the merge zone stays long
ARC_STEP = 3.0                   # degrees between path points on a bend

# Join (straight_road_with_slip_road). The merge zone (X_JOIN to X_END, 58 m) is long enough for
# an articulated truck at 70 km/h to match the traffic and join it in light and medium traffic
# (tests/test_driver_kit.py runs that sweep).
X_JOIN = 12.0                    # the slip road is beside lane 1 from here
X_END = 70.0                     # the extra lane ends here (the slip_road path ends here)
X_TAPER = 79.0                   # the taper meets lane 1 here, just past the right edge

# Leave (straight_road_with_exit_slip)
X_OPEN = 0.0                     # the extra lane starts to open here
X_FULL = 10.0                    # full width from here
X_LEAVE = 30.0                   # the exit slip road bends away from here
X_EXIT_PATH = 6.0                # vehicles may start moving into the exit from here


def lane_y(k: int) -> float:
    return EDGE_Y + (k - 0.5) * LANE_W


def top_y(lanes: int) -> float:
    return EDGE_Y + lanes * LANE_W


def _arc(cx: float, cy: float, a0: float, a1: float, r: float = RADIUS) -> list[tuple[float, float]]:
    n = max(1, round(abs(a1 - a0) / ARC_STEP))
    return [(cx + r * math.cos(math.radians(a0 + (a1 - a0) * i / n)),
             cy + r * math.sin(math.radians(a0 + (a1 - a0) * i / n))) for i in range(n + 1)]


def _join_centre(start_y: float) -> list[tuple[float, float]]:
    """Centre line of the joining slip road, from below the frame to where it is beside lane 1."""
    arc = _arc(X_JOIN, AUX_Y - JOIN_RADIUS, 90.0 + JOIN_ANGLE, 90.0, JOIN_RADIUS)
    x, y = arc[0]
    d = y - start_y
    # The straight approach comes in at the bend's own angle, so there is no kink.
    return [(x - d / math.tan(math.radians(JOIN_ANGLE)), start_y)] + arc


def _exit_centre(end_y: float) -> list[tuple[float, float]]:
    """Centre line of the exit slip road, from where it leaves lane 1's side to below the frame."""
    arc = _arc(X_LEAVE, AUX_Y - RADIUS, 90.0, 90.0 - ANGLE)
    x, y = arc[-1]
    d = y - end_y
    return arc + [(x + d, end_y)]


def _lanes(lanes: int) -> dict[str, Path2D]:
    return {f"lane_{k}": Path2D([(0.0, lane_y(k)), (ROAD_END, lane_y(k))]) for k in range(1, lanes + 1)}


# ---- drawing helpers (Manim is imported only when a road is drawn) ----------

def _normals(points):
    """Unit normal to the left of travel at every point (averaged at corners)."""
    out = []
    for i in range(len(points)):
        a = points[max(i - 1, 0)]
        b = points[min(i + 1, len(points) - 1)]
        h = math.atan2(b[1] - a[1], b[0] - a[0])
        out.append((-math.sin(h), math.cos(h)))
    return out


def _offset(points, d: float):
    """The polyline moved sideways by d metres (left of travel if d > 0)."""
    return [(x + nx * d, y + ny * d) for (x, y), (nx, ny) in zip(points, _normals(points))]


def _band(points, width: float, colour: str):
    from manim import Polygon

    left, right = _offset(points, width / 2), _offset(points, -width / 2)
    pts = [(x, y, 0.0) for x, y in left + right[::-1]]
    return Polygon(*pts, fill_color=colour, fill_opacity=1, stroke_width=0)


def _poly(points, colour: str):
    from manim import Polygon

    return Polygon(*[(x, y, 0.0) for x, y in points], fill_color=colour, fill_opacity=1, stroke_width=0)


def _rect(x0: float, y0: float, x1: float, y1: float, colour: str):
    return _poly([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], colour)


def _dashes(x0: float, x1: float, y: float, dash: float, gap: float, colour: str) -> list:
    out, x = [], x0
    while x + dash <= x1 + 1e-9:
        out.append(_rect(x, y - LINE_W / 2, x + dash, y + LINE_W / 2, colour))
        x += dash + gap
    return out


def _seg_dist(px, py, a, b) -> float:
    (x0, y0), (x1, y1) = a, b
    dx, dy = x1 - x0, y1 - y0
    t = max(0.0, min(1.0, ((px - x0) * dx + (py - y0) * dy) / (dx * dx + dy * dy)))
    return math.hypot(px - x0 - t * dx, py - y0 - t * dy)


def _line_dist(px, py, points) -> float:
    return min(_seg_dist(px, py, a, b) for a, b in zip(points, points[1:]))


def _trees(style, frame, road_low: float, road_high: float, slip=None):
    """Round trees on the verge, from a fixed seed so every video of a layout looks the same."""
    from manim import Circle

    from vidkit.callouts import flatten

    x0, y0, x1, y1 = frame
    rng = random.Random(7)
    placed: list[tuple[float, float, float]] = []
    for _ in range(600):
        if len(placed) >= 22:
            break
        x, y, r = rng.uniform(x0, x1), rng.uniform(y0, y1), rng.uniform(1.1, 1.6)
        if road_low - r - 1.5 < y < road_high + r + 1.5:
            continue
        if slip is not None and _line_dist(x, y, slip) < LANE_W / 2 + SHOULDER + r + 1.5:
            continue
        if any(math.hypot(x - a, y - b) < 9.0 for a, b, _ in placed):
            continue
        placed.append((x, y, r))
    if not placed:
        return []
    base = [Circle(radius=r, fill_color=style.colours.get("tree", "#87A162"), fill_opacity=1,
                   stroke_width=0).move_to((x, y, 0)) for x, y, r in placed]
    light = [Circle(radius=0.55 * r, fill_color=style.colours.get("tree_light", "#9DB878"), fill_opacity=1,
                    stroke_width=0).move_to((x - 0.25 * r, y + 0.25 * r, 0)) for x, y, r in placed]
    return [flatten(_group(base)), flatten(_group(light))]


def _group(items):
    from manim import VGroup

    return VGroup(*items)


def _frame(view) -> tuple[float, float, float, float]:
    cx, cy, w = view
    h = w * 9 / 16
    return cx - w / 2 - 4, cy - h / 2 - 3, cx + w / 2 + 4, cy + h / 2 + 3


def _road(style, lanes: int, bottom_line: list[tuple[float, float, str]], extra_tarmac=(), extra_lines=(),
          low: float = EDGE_Y, slip=None, view=None):
    """The main road plus a layout's own pieces. bottom_line lists (x0, x1, kind) runs of
    lane 1's lower edge line, kind "solid" or "aux" (short dashes beside the extra lane)."""
    from vidkit.callouts import flatten

    c = style.colours
    grey, white = c.get("road", "#7D848C"), c.get("line", "#F2F4F5")
    top = top_y(lanes)
    x0, x1 = DRAW_X
    tarmac = [_rect(x0, EDGE_Y - SHOULDER, x1, top + SHOULDER, grey)]
    tarmac += [_poly(p, grey) if isinstance(p, list) else p for p in extra_tarmac]
    dashes = []
    for k in range(1, lanes):
        dashes += _dashes(x0, x1, EDGE_Y + k * LANE_W, DASH, GAP, white)
    solid = [_rect(x0, top - LINE_W / 2, x1, top + LINE_W / 2, white)]
    for a, b, kind in bottom_line:
        if kind == "aux":
            dashes += _dashes(a, b, EDGE_Y, AUX_DASH, AUX_GAP, white)
        else:
            solid.append(_rect(a, EDGE_Y - LINE_W / 2, b, EDGE_Y + LINE_W / 2, white))
    solid += [_band(pts, LINE_W, white) for pts in extra_lines]
    parts = tarmac + [flatten(_group(dashes))] + solid
    parts += _trees(style, _frame(view), low - SHOULDER, top + SHOULDER, slip)
    return _group(parts)


# ---- layouts -----------------------------------------------------------------

class StraightRoad:
    """A straight road. Highlights: a stretch of lane 1 or lane 2 ahead."""
    lane_counts = LANE_COUNTS
    starts = {"left_edge"}
    highlights = {
        "lane_1_ahead": (30.0, EDGE_Y - 0.3, 54.0, EDGE_Y + LANE_W + 0.3),
        "lane_2_ahead": (30.0, EDGE_Y + LANE_W - 0.3, 54.0, EDGE_Y + 2 * LANE_W + 0.3),
    }

    def lane_paths(self, lanes: int) -> dict[str, Path2D]:
        return _lanes(lanes)

    def view(self, lanes: int) -> tuple[float, float, float]:
        """Camera (x centre, y centre, width) in metres: the road a little below the middle."""
        return (VIEW_CX, (EDGE_Y + top_y(lanes)) / 2 - 1.5, VIEW_W)

    def draw(self, style, lanes: int):
        return _road(style, lanes, [(DRAW_X[0], DRAW_X[1], "solid")], view=self.view(lanes))


class StraightRoadWithSlipRoad:
    """Join. The slip road comes in from below at 45 degrees, bends, and runs beside lane 1
    from x 12 to 70 (the merge zone). After x 70 the extra lane tapers into lane 1 by x 79.
    A vehicle on the slip road stops at its end unless it merges."""
    lane_counts = LANE_COUNTS
    starts = {"left_edge", "slip_road"}
    highlights = {
        "merge_zone": (X_JOIN, EDGE_Y - LANE_W - 0.3, X_END, EDGE_Y + LANE_W + 0.3),
        "slip_road_end": (X_END - 12.0, EDGE_Y - LANE_W - 0.3, X_END + 3.0, EDGE_Y + 0.3),
    }

    def lane_paths(self, lanes: int) -> dict[str, Path2D]:
        paths = _lanes(lanes)
        paths["slip_road"] = Path2D(_join_centre(OFF_Y) + [(X_END, AUX_Y)])
        return paths

    def view(self, lanes: int) -> tuple[float, float, float]:
        return (VIEW_CX, SLIP_CY, VIEW_W)

    def road_band(self, lanes: int) -> tuple[float, float]:
        """y range where blind spot zones may show: down to the outer edge of the extra lane's
        tarmac, so a truck on it keeps its zones; up to the top lane's edge."""
        return (AUX_Y - LANE_W / 2 - SHOULDER, top_y(lanes))

    def draw(self, style, lanes: int):
        grey = style.colours.get("road", "#7D848C")
        centre = _join_centre(OFF_Y - 20.0)
        low = EDGE_Y - LANE_W
        tarmac = [_band(centre + [(X_JOIN + 1.0, AUX_Y)], LANE_W + 2 * SHOULDER, grey),
                  [(X_JOIN, low - SHOULDER), (X_END, low - SHOULDER), (X_END, EDGE_Y), (X_JOIN, EDGE_Y)],
                  [(X_END, low - SHOULDER), (X_TAPER + 2.0, EDGE_Y - SHOULDER), (X_TAPER, EDGE_Y), (X_END, EDGE_Y)]]
        outer = _offset(centre, -LANE_W / 2) + [(X_END, low), (X_TAPER, EDGE_Y), (X_TAPER + 0.5, EDGE_Y)]
        inner = _offset(centre, LANE_W / 2)
        bottom = [(DRAW_X[0], X_JOIN, "solid"), (X_JOIN, X_TAPER, "aux"), (X_TAPER, DRAW_X[1], "solid")]
        return _road(style, lanes, bottom, tarmac, [outer, inner], low, centre, self.view(lanes))


class StraightRoadWithExitSlip:
    """Leave. An extra lane opens beside lane 1 from x 0 (full width at x 10), then bends
    away below from x 30 as the exit slip road. A vehicle told to exit moves into it from
    x 6 on."""
    lane_counts = LANE_COUNTS
    starts = {"left_edge"}
    highlights = {
        "exit_zone": (X_FULL, EDGE_Y - LANE_W - 0.3, X_LEAVE, EDGE_Y + LANE_W + 0.3),
        "exit_bend": (X_LEAVE - 2.0, AUX_Y - 13.0, X_LEAVE + 22.0, EDGE_Y + 0.3),
    }

    def lane_paths(self, lanes: int) -> dict[str, Path2D]:
        paths = _lanes(lanes)
        paths["exit"] = Path2D([(X_EXIT_PATH, AUX_Y)] + _exit_centre(OFF_Y))
        return paths

    def view(self, lanes: int) -> tuple[float, float, float]:
        return (VIEW_CX, SLIP_CY, VIEW_W)

    def road_band(self, lanes: int) -> tuple[float, float]:
        """y range where blind spot zones may show: down to the outer edge of the extra lane's
        tarmac, so a truck on it keeps its zones; up to the top lane's edge."""
        return (AUX_Y - LANE_W / 2 - SHOULDER, top_y(lanes))

    def draw(self, style, lanes: int):
        grey = style.colours.get("road", "#7D848C")
        centre = _exit_centre(OFF_Y - 20.0)
        low = EDGE_Y - LANE_W
        tarmac = [_band([(X_LEAVE - 1.0, AUX_Y)] + centre, LANE_W + 2 * SHOULDER, grey),
                  [(X_FULL, low - SHOULDER), (X_LEAVE, low - SHOULDER), (X_LEAVE, EDGE_Y), (X_FULL, EDGE_Y)],
                  [(X_OPEN, EDGE_Y), (X_OPEN - 2.0, EDGE_Y - SHOULDER), (X_FULL, low - SHOULDER), (X_FULL, EDGE_Y)]]
        outer = [(X_OPEN - 0.5, EDGE_Y), (X_OPEN, EDGE_Y), (X_FULL, low)] + _offset(centre, -LANE_W / 2)
        inner = _offset(centre, LANE_W / 2)
        bottom = [(DRAW_X[0], X_OPEN, "solid"), (X_OPEN, X_LEAVE, "aux"), (X_LEAVE, DRAW_X[1], "solid")]
        return _road(style, lanes, bottom, tarmac, [outer, inner], low, centre, self.view(lanes))


LAYOUTS = {
    "straight_road": StraightRoad(),
    "straight_road_with_slip_road": StraightRoadWithSlipRoad(),
    "straight_road_with_exit_slip": StraightRoadWithExitSlip(),
}
