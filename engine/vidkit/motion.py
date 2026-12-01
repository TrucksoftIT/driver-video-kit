"""Movement simulation: where every vehicle is on every frame.

Units are metres and seconds; x to the right, y up, travel left to right. Each vehicle
drives along a named path (lane_1 .. lane_n, slip_road, exit) and follows the nearest
vehicle ahead in its lane with the Intelligent Driver Model. A vehicle moving sideways
(lane change, merge, exit) counts in both lanes until the move ends. State is kept in
NumPy arrays (one entry per vehicle) so long videos with heavy traffic stay quick.

How a vehicle on the slip road brakes for its end and fits in to merge is in merging.py.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import NamedTuple

import numpy as np

from . import traffic as bg
from .actions import Action, schedule
from .errors import VidkitError
from .idm import MAX_DECEL, S0, SAFE_DECEL, T_HEADWAY, equilibrium_speed, idm_accel
from .merging import MERGE_INTO, end_brake, fit_in, mergers
from .scene import Scene
from .timing import Timeline

MOVE_S = 2.0               # a lane change or merge moves sideways over this many seconds
MAX_SIDE_ANGLE = 0.4       # radians; the most a vehicle turns while moving sideways
DEFAULT_SPEED_KMH = 50.0   # cruising speed of named vehicles when the scene has no traffic
DEAD_END = "slip_road"     # vehicles on this path stop at its end unless they merge
_PATH_KEY = 1.0e7          # path k's segments sort after path k-1's in the segment table


@dataclass
class Trajectories:
    fps: int
    positions: dict[str, np.ndarray]                       # id -> (frames, 3): x, y, heading
    types: dict[str, str] = field(default_factory=dict)    # id -> vehicle type
    colours: dict[str, str] = field(default_factory=dict)  # id -> style colour name
    unfinished: dict[str, str] = field(default_factory=dict)  # id -> merge, change_lane or exit not done


class _Index(NamedTuple):
    rows: np.ndarray      # vehicle rows, grouped by lane, front first
    lanes: np.ndarray     # lane (path number) of each entry in rows
    follower: np.ndarray  # every (follower, leader) pair in the same lane
    leader: np.ndarray


def _lane_num(path: str | None) -> int | None:
    if path and path.startswith("lane_") and path[5:].isdigit():
        return int(path[5:])
    return None


class _Sim:
    def __init__(self, scene: Scene, kit, paths: dict, fps: int, total: float):
        self.names = list(paths)
        self.pid = {n: k for k, n in enumerate(self.names)}
        self.P = [paths[n] for n in self.names]
        self.dt = 1.0 / fps
        self._segment_table()
        self.dead = self.pid.get(DEAD_END, -1)
        if self.dead >= 0:
            slip = paths[DEAD_END]
            self.end_x = slip.points[-1][0]
            z = kit.layouts[scene.layout].highlights.get("merge_zone")
            self.zone = (min(z[0], z[2]), max(z[0], z[2])) if z else (slip.points[0][0], self.end_x)
        rows = bg.place_vehicles(scene, kit.vehicle_types, paths, total)
        self.types = {r.id: r.type for r in rows}
        self.colours = {r.id: r.colour for r in rows}
        n = len(rows)
        self.ids = [r.id for r in rows]
        self.row = {vid: i for i, vid in enumerate(self.ids)}
        self.half = np.array([r.half for r in rows])
        self.path = np.array([self.pid[r.path] for r in rows], dtype=int)
        self.s = np.array([r.s for r in rows])
        speed = (scene.traffic.speed_kmh if scene.traffic else DEFAULT_SPEED_KMH) / 3.6
        self.v, self.v0, self.cruise_v0 = np.zeros(n), np.full(n, speed), np.full(n, speed)
        self.T, self.decel, self.brake_to = np.full(n, T_HEADWAY), np.full(n, 3.0), np.full(n, np.nan)
        self.origin, self.y0, self.t_move = np.full(n, -1, dtype=int), np.zeros(n), np.zeros(n)
        self.want: dict[int, str] = {}   # vehicle row -> path it is trying to move to
        self.courtesy = scene.traffic.courtesy if scene.traffic is not None else True
        self.task: dict[int, str] = {}   # vehicle row -> the sideways action it was given last
        self._initial_speeds()

    def _segment_table(self) -> None:
        """One table of every path's segments, so all positions come from one lookup."""
        rows, first, last = [], [], []
        for k, p in enumerate(self.P):
            first.append(len(rows))
            for j in range(len(p.points) - 1):
                (x0, y0), (x1, y1) = p.points[j], p.points[j + 1]
                c0 = p._cum[j]
                rows.append((k * _PATH_KEY + c0, c0, p._cum[j + 1] - c0, x0, y0, x1 - x0, y1 - y0,
                             math.atan2(y1 - y0, x1 - x0)))
            last.append(len(rows) - 1)
        self.seg = np.array(rows).T
        self.seg_first, self.seg_last = np.array(first), np.array(last)

    # ---- geometry and lanes -------------------------------------------------

    def poses(self) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        key, c0, length, x0, y0, dx, dy, head = self.seg
        i = np.searchsorted(key, self.path * _PATH_KEY + self.s, side="right") - 1
        i = np.minimum(np.maximum(i, self.seg_first[self.path]), self.seg_last[self.path])
        t = (self.s - c0[i]) / length[i]
        x, y, h = x0[i] + dx[i] * t, y0[i] + dy[i] * t, head[i]
        mv = self.origin >= 0
        if mv.any():
            u = np.minimum(self.t_move[mv] / MOVE_S, 1.0)
            shift = y[mv] - self.y0[mv]
            side = shift * (6 * u - 6 * u * u) / MOVE_S
            y[mv] = self.y0[mv] + shift * (3 * u * u - 2 * u ** 3)
            h[mv] += np.clip(np.arctan2(side, np.maximum(self.v[mv], 2.0)), -MAX_SIDE_ANGLE, MAX_SIDE_ANGLE)
        return x, y, h

    def _index(self, x: np.ndarray) -> _Index:
        """Every lane's vehicles, front (largest x) first, in one sort. A vehicle moving
        sideways is listed in both lanes."""
        mv = np.flatnonzero(self.origin >= 0)
        rows = np.concatenate([np.arange(len(self.ids)), mv])
        lanes = np.concatenate([self.path, self.origin[mv]])
        o = np.lexsort((rows, -x[rows], lanes))
        rows, lanes = rows[o], lanes[o]
        same = lanes[1:] == lanes[:-1]
        return _Index(rows, lanes, rows[1:][same], rows[:-1][same])

    def _gap(self, x, back, front):
        return x[front] - x[back] - self.half[front] - self.half[back]

    def _initial_speeds(self) -> None:
        x = self.poses()[0]
        index = self._index(x)
        f, lead = index.follower, index.leader
        gap = np.full(len(self.ids), np.inf)
        np.minimum.at(gap, f, self._gap(x, f, lead))
        if self.dead >= 0:
            m = self.path == self.dead
            gap[m] = np.minimum(gap[m], self.end_x - x[m] - self.half[m] + S0)
        for i in range(len(self.ids)):
            if np.isfinite(gap[i]):
                self.v[i] = min(self.v0[i], equilibrium_speed(gap[i], self.v0[i], self.T[i]))
            else:
                self.v[i] = self.v0[i]

    # ---- sideways moves -----------------------------------------------------

    def _safe(self, i: int, target: int, x, index) -> bool:
        """IDM safety: neither the mover nor its new follower brakes harder than SAFE_DECEL,
        and both gaps are longer than the minimum gap."""
        order = index.rows[(index.lanes == target) & (index.rows != i)]
        k = int(np.count_nonzero(x[order] >= x[i]))
        if k > 0:
            j = order[k - 1]
            gap = self._gap(x, i, j)
            if gap <= S0 or idm_accel(self.v[i], self.v0[i], self.T[i], gap, self.v[i] - self.v[j]) < -SAFE_DECEL:
                return False
        if k < order.size:
            j = order[k]
            gap = self._gap(x, j, i)
            if gap <= S0 or idm_accel(self.v[j], self.v0[j], self.T[j], gap, self.v[j] - self.v[i]) < -SAFE_DECEL:
                return False
        return True

    def _next_path(self, i: int, x: float) -> str | None:
        """The path to move to now, or None if this is not the place."""
        here, want = self.names[self.path[i]], self.want[i]
        a, b = _lane_num(here), _lane_num(want)
        if a is not None and b is not None:
            return f"lane_{a + (1 if b > a else -1)}"
        if want == MERGE_INTO and here == DEAD_END:
            return want if self.zone[0] <= x <= self.zone[1] else None
        pts = self.P[self.pid[want]].points
        return want if pts[0][0] <= x <= pts[-1][0] else None

    def _try_moves(self, x, y, index):
        for i in sorted(self.want):
            if self.origin[i] >= 0:
                continue
            nxt = self._next_path(i, x[i])
            if nxt is None or not self._safe(i, self.pid[nxt], x, index):
                continue
            self.origin[i], self.y0[i], self.t_move[i] = self.path[i], y[i], 0.0
            self.path[i], self.s[i] = self.pid[nxt], self.P[self.pid[nxt]].project(x[i], y[i])
            if nxt == self.want[i]:
                del self.want[i]
            index = self._index(x)
        return index

    # ---- one time step ------------------------------------------------------

    def step(self, x, y, index):
        """Move everything on by one time step. Returns the new (x, y, heading) and index."""
        index = self._try_moves(x, y, index)
        v = self.v
        acc = idm_accel(v, self.v0, self.T)
        f, lead = index.follower, index.leader
        if f.size:
            a = idm_accel(v[f], self.v0[f], self.T[f], self._gap(x, f, lead), v[f] - v[lead])
            np.minimum.at(acc, f, a)
        if self.dead >= 0:
            m = self.path == self.dead
            acc[m] = np.minimum(acc[m], end_brake(self, np.flatnonzero(m), x))
            waiting = mergers(self)
            if waiting.size:
                fit_in(self, waiting, x, acc, index)
        braking = ~np.isnan(self.brake_to)
        acc = np.where(braking, np.minimum(acc, -self.decel), acc)
        acc = np.maximum(acc, -MAX_DECEL)
        nv = v + acc * self.dt
        stops = nv < 0
        safe_acc = np.where(stops, acc, -1.0)
        self.s += np.where(stops, -v * v / (2 * safe_acc), (v + nv) / 2 * self.dt)
        nv = np.maximum(nv, 0.0)
        done = braking & (nv <= np.nan_to_num(self.brake_to, nan=-1.0))
        nv[done] = self.brake_to[done]
        self.v0[done] = self.brake_to[done]
        self.brake_to[done] = np.nan
        self.v = nv
        moving = self.origin >= 0
        self.t_move[moving] += self.dt
        self.origin[moving & (self.t_move >= MOVE_S - 1e-9)] = -1
        return self._guard()

    def _guard(self):
        """Safety net: nobody ends a step closer to the vehicle ahead than bumper to bumper.
        Checked for all vehicles at once; fixed one by one only when something is wrong."""
        pose = self.poses()
        x = pose[0]
        index = self._index(x)
        f, lead = index.follower, index.leader
        bad = bool(np.any(x[f] > x[lead] - self.half[lead] - self.half[f] + 1e-9))
        if self.dead >= 0:
            m = self.path == self.dead
            bad = bad or bool(np.any(x[m] > self.end_x - self.half[m] + 1e-9))
        if bad:
            self._fix_overlaps(x)
            pose = self.poses()
            index = self._index(pose[0])
        return pose, index

    def _fix_overlaps(self, x) -> None:
        ahead: dict[int, tuple[float, float, float]] = {}
        for i in sorted(range(len(self.ids)), key=lambda i: (-x[i], i)):
            p, half = self.P[self.path[i]], self.half[i]
            lanes = [self.path[i]] + ([self.origin[i]] if self.origin[i] >= 0 else [])
            limit, lead_v = math.inf, math.inf
            for lane in lanes:
                if lane in ahead and ahead[lane][0] - ahead[lane][1] - half < limit:
                    limit, lead_v = ahead[lane][0] - ahead[lane][1] - half, ahead[lane][2]
            if self.path[i] == self.dead and self.end_x - half < limit:
                limit, lead_v = self.end_x - half, 0.0
            xi = p.point_at(self.s[i])[0]
            if xi > limit + 1e-9:
                for _ in range(5):
                    self.s[i] -= (xi - limit) / max(math.cos(p.heading_at(self.s[i])), 0.2) + 1e-9
                    xi = p.point_at(self.s[i])[0]
                    if xi <= limit:
                        break
                self.v[i] = min(self.v[i], lead_v)
            for lane in lanes:
                ahead[lane] = (xi, half, self.v[i])

    # ---- actions ------------------------------------------------------------

    def apply(self, act: Action) -> None:
        i, p = self.row[act.vehicle], act.params
        here = self.names[self.path[i]]
        if act.do == "cruise":
            if p["speed_kmh"] >= 0:
                self.cruise_v0[i] = p["speed_kmh"] / 3.6
            self.v0[i], self.brake_to[i] = self.cruise_v0[i], np.nan
        elif act.do == "follow":
            self.T[i], self.v0[i], self.brake_to[i] = p["headway_s"], self.cruise_v0[i], np.nan
        elif act.do in ("brake", "stop"):
            self.brake_to[i], self.decel[i] = p.get("to_kmh", 0.0) / 3.6, p.get("decel", 3.0)
            if self.v[i] <= self.brake_to[i]:
                self.v0[i], self.brake_to[i] = self.brake_to[i], np.nan
        elif act.do == "change_lane":
            self.task[i] = act.do
            if _lane_num(here) is None:
                raise VidkitError(f"Vehicle {act.vehicle} is on the {here.replace('_', ' ')}. "
                                  f"It can change lane only from a lane.")
            self.want[i] = f"lane_{int(p['to'])}"
        elif act.do == "merge":
            if MERGE_INTO in (here, self.want.get(i)):
                return
            if here != DEAD_END:
                raise VidkitError(f"Vehicle {act.vehicle} can merge only from the slip road.")
            self.want[i], self.task[i] = MERGE_INTO, act.do
            self.v0[i], self.brake_to[i] = self.cruise_v0[i], np.nan
        elif act.do == "exit":
            self.want[i], self.task[i] = "exit", act.do
        if self.want.get(i) == here:
            del self.want[i]


def simulate(scene: Scene, kit, timeline: Timeline, fps: int) -> Trajectories:
    if isinstance(fps, bool) or not isinstance(fps, int) or fps <= 0:
        raise VidkitError(f"The frame rate must be a whole number above 0, not {fps}.")
    layout = kit.layouts.get(scene.layout)
    if layout is None:
        raise VidkitError(f"The layout '{scene.layout}' is not in the kit.")
    paths = layout.lane_paths(scene.lanes)
    actions = schedule(scene, timeline, paths)
    sim = _Sim(scene, kit, paths, fps, timeline.total)
    frames = math.ceil(timeline.total * fps - 1e-9)
    out = np.empty((len(sim.ids), frames, 3))
    nxt = 0
    pose = sim.poses()
    index = sim._index(pose[0])
    for f in range(frames):
        t = f / fps
        while nxt < len(actions) and actions[nxt].start <= t + 1e-9:
            sim.apply(actions[nxt])
            nxt += 1
        out[:, f, 0], out[:, f, 1], out[:, f, 2] = pose
        if f < frames - 1:
            pose, index = sim.step(pose[0], pose[1], index)
    unfinished = {sim.ids[i]: task for i, task in sim.task.items() if i in sim.want or sim.origin[i] >= 0}
    return Trajectories(fps, {vid: out[i] for i, vid in enumerate(sim.ids)}, sim.types, sim.colours, unfinished)
