"""The fixed camera: where metres land in the Manim frame, and which vehicles it can see."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .errors import VidkitError
from .motion import Trajectories

FIT_MARGIN = 0.08       # share of the view left empty around the fitted lane paths
VIEW_MARGIN = 2.0       # frame units around the view where a vehicle still counts as visible


@dataclass(frozen=True)
class View:
    cx: float
    cy: float
    scale: float        # frame units per metre

    def to_frame(self, x: float, y: float) -> tuple[float, float, float]:
        return ((x - self.cx) * self.scale, (y - self.cy) * self.scale, 0.0)


def make_view(layout, lanes: int, frame_w: float, frame_h: float) -> View:
    if hasattr(layout, "view"):
        cx, cy, width_m = layout.view(lanes)
        if not width_m > 0:
            raise VidkitError("The layout's view must have a width above 0 metres.")
        return View(float(cx), float(cy), frame_w / float(width_m))
    pts = [p for path in layout.lane_paths(lanes).values() for p in path.points]
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    w, h = max(max(xs) - min(xs), 1.0), max(max(ys) - min(ys), 1.0)
    scale = min(frame_w / w, frame_h / h) * (1 - 2 * FIT_MARGIN)
    return View((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2, scale)


def vehicles_in_view(traj: Trajectories, view: View, frame_w: float, frame_h: float, f0: int, f1: int,
                     margin: float = VIEW_MARGIN) -> list[str]:
    """Ids of the vehicles inside the view (plus margin) on some frame in [f0, f1)."""
    out = []
    for vid, pos in traj.positions.items():
        seg = pos[f0:f1]
        inside = ((np.abs((seg[:, 0] - view.cx) * view.scale) <= frame_w / 2 + margin)
                  & (np.abs((seg[:, 1] - view.cy) * view.scale) <= frame_h / 2 + margin))
        if np.any(inside):
            out.append(vid)
    return out


def chunks(f0: int, f1: int, size: int) -> list[tuple[int, int]]:
    """Split the frames [f0, f1) into runs of at most size frames."""
    return [(a, min(a + size, f1)) for a in range(f0, f1, size)]
