"""Paths on the road: polylines in metres, looked up by distance along them."""
from __future__ import annotations

import math
from bisect import bisect_right

from .errors import VidkitError


class Path2D:
    """A polyline from a list of (x, y) points in metres.

    Positions are looked up by arc length s. Past either end the path carries on
    straight along its first or last segment, so traffic can drive off screen.
    """

    def __init__(self, points):
        pts = [(float(x), float(y)) for x, y in points]
        if len(pts) < 2:
            raise VidkitError("A path needs at least two points.")
        cum = [0.0]
        for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
            d = math.hypot(x1 - x0, y1 - y0)
            if d <= 0:
                raise VidkitError("A path has two points in the same place.")
            cum.append(cum[-1] + d)
        self.points = pts
        self._cum = cum
        self.length = cum[-1]

    def _segment(self, s: float) -> int:
        i = bisect_right(self._cum, s) - 1
        return min(max(i, 0), len(self.points) - 2)

    def point_at(self, s: float) -> tuple[float, float]:
        i = self._segment(s)
        (x0, y0), (x1, y1) = self.points[i], self.points[i + 1]
        t = (s - self._cum[i]) / (self._cum[i + 1] - self._cum[i])
        return (x0 + (x1 - x0) * t, y0 + (y1 - y0) * t)

    def heading_at(self, s: float) -> float:
        i = self._segment(s)
        (x0, y0), (x1, y1) = self.points[i], self.points[i + 1]
        return math.atan2(y1 - y0, x1 - x0)

    def project(self, x: float, y: float) -> float:
        """Arc length of the point on the path nearest to (x, y), using the straight extensions."""
        best, best_s = math.inf, 0.0
        last = len(self.points) - 2
        for i in range(last + 1):
            (x0, y0), (x1, y1) = self.points[i], self.points[i + 1]
            seg = self._cum[i + 1] - self._cum[i]
            t = ((x - x0) * (x1 - x0) + (y - y0) * (y1 - y0)) / (seg * seg)
            if i > 0:
                t = max(t, 0.0)
            if i < last:
                t = min(t, 1.0)
            px, py = x0 + (x1 - x0) * t, y0 + (y1 - y0) * t
            d = math.hypot(x - px, y - py)
            if d < best:
                best, best_s = d, self._cum[i] + t * seg
        return best_s
