"""Vehicle parts and where each part is on every frame.

Most vehicles are one rigid body: its pose is the simulated pose. An articulated truck or
tanker is drawn as a cab and a trailer. The simulation still moves it as one body of its
full length (that keeps the spacing rules simple), centred on its path. Here the cab rides
on that path: its front is where the body's centre will be half a length later, and its
back (the hitch) is a cab length behind on the same trail, so the cab stays in its lane on
bends. The trailer is pulled by the hitch like a real one (a tractrix): every frame its rear
axle moves straight towards the hitch, keeping its distance. So the trailer bends on curves
and during merges, cuts a little inside a bend, and runs straight on a straight road. No
Manim here, so the poses are quick to test.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

ARTICULATED = ("articulated", "tanker")
CAB_LEN = 3.2          # metres: the visible cab of an articulated vehicle
HITCH_GAP = 0.4        # metres between the back of the cab and the front of the trailer
AXLE_SHARE = 0.5        # the trailer's rear axle sits this share of its length behind the hitch (kept short
                       # so off-tracking stays inside the lane on the kit's tight bends)


@dataclass(frozen=True)
class Part:
    name: str          # body, cab or trailer
    length: float      # metres


def is_articulated(vtype: str) -> bool:
    return any(w in vtype for w in ARTICULATED)


def parts(vtype: str, length: float) -> list[Part]:
    """The rigid parts of a vehicle, front first."""
    if is_articulated(vtype) and length > CAB_LEN + HITCH_GAP + 1.0:
        return [Part("cab", CAB_LEN), Part("trailer", length - CAB_LEN - HITCH_GAP)]
    return [Part("body", length)]


def _unit(h: np.ndarray) -> np.ndarray:
    return np.stack([np.cos(h), np.sin(h)], axis=-1)


def _along_trail(points: np.ndarray, ahead: float, h_first: float, h_last: float) -> np.ndarray:
    """For every frame, the point this many metres further along the trail of points (behind
    when ahead < 0). Before the first frame and after the last, the trail runs straight along
    the first or last heading."""
    step = np.hypot(*np.diff(points, axis=0).T)
    # Distance travelled, made strictly increasing so stops do not trip interp.
    travelled = np.concatenate([[0.0], np.cumsum(step)]) + np.arange(len(points)) * 1e-9
    want = travelled + ahead
    out = np.column_stack([np.interp(want, travelled, points[:, 0]), np.interp(want, travelled, points[:, 1])])
    before, after = want < travelled[0], want > travelled[-1]
    if before.any():
        out[before] = points[0] + _unit(np.full(int(before.sum()), h_first)) * (want[before, None] - travelled[0])
    if after.any():
        out[after] = points[-1] + _unit(np.full(int(after.sum()), h_last)) * (want[after, None] - travelled[-1])
    return out


def _heading(ahead: np.ndarray, behind: np.ndarray, fallback: np.ndarray) -> np.ndarray:
    along = ahead - behind
    h = np.arctan2(along[:, 1], along[:, 0])
    short = np.hypot(along[:, 0], along[:, 1]) < 1e-6
    h[short] = fallback[short]
    # Stay close to the simulated heading (no jumps of a full turn).
    return fallback + (h - fallback + np.pi) % (2 * np.pi) - np.pi


def _tractrix(hitch: np.ndarray, wheelbase: float, h0: float) -> np.ndarray:
    """Rear axle positions of a trailer pulled by hitch: each frame the axle moves straight
    towards the hitch until it is wheelbase behind it again."""
    axle = np.empty_like(hitch)
    a = hitch[0] - _unit(np.array(h0)) * wheelbase
    for k, hk in enumerate(hitch):
        d = hk - a
        n = float(np.hypot(d[0], d[1]))
        if n > 1e-9:
            a = hk - d / n * wheelbase
        axle[k] = a
    return axle


def part_poses(vtype: str, length: float, pos: np.ndarray) -> list[np.ndarray]:
    """One (frames, 3) array of x, y, heading per part (front first), from the vehicle's
    simulated poses pos (frames, 3)."""
    pos = np.asarray(pos, dtype=float)
    ps = parts(vtype, length)
    if len(ps) == 1:
        return [pos]
    cab, trailer = ps
    h = pos[:, 2]
    centre = pos[:, :2]
    front = _along_trail(centre, length / 2, h[0], h[-1])
    hitch = _along_trail(centre, length / 2 - cab.length - HITCH_GAP, h[0], h[-1])
    ch = _heading(front, hitch, h)
    cab_pose = np.column_stack([front - _unit(ch) * (cab.length / 2), ch])
    axle = _tractrix(hitch, trailer.length * AXLE_SHARE, ch[0])
    th = _heading(hitch, axle, ch)
    trailer_pose = np.column_stack([hitch - _unit(th) * (trailer.length / 2), th])
    return [cab_pose, trailer_pose]
