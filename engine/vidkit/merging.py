"""Merging from the slip road, the way a driver on an acceleration lane does it.

Every vehicle on the slip road brakes for its end only when it must (END_BRAKE). A vehicle
waiting to merge fits in near the merge zone: it keeps a safe gap behind the lane 1 vehicle
just ahead of it (braking at most FIT_DECEL), and, if the scene's traffic is courteous, the
lane 1 vehicle just behind it eases off (braking at most COURTESY_DECEL, a comfortable brake)
while the merging vehicle keeps a fair speed. So a truck can match the speed of the traffic
and join it. With `courtesy: off` nobody makes room: the merging vehicle waits for a real gap.

The functions take the motion simulation (motion._Sim) and work on its arrays.
"""
from __future__ import annotations

import math

import numpy as np

from .idm import A_MAX, B_COMF, DELTA, S0, idm_accel

MERGE_INTO = "lane_1"
MERGE_LOOK = 30.0          # metres before the merge zone where a merging vehicle starts to fit in
COURTESY_DECEL = B_COMF    # m/s2: the most a lane 1 vehicle brakes to let a merging vehicle in
FIT_DECEL = 3.0            # m/s2: the most a merging vehicle brakes to drop in behind a lane 1 vehicle
YIELD_SPEED_SHARE = 0.6    # lane 1 vehicles make room only while the merging vehicle keeps this share
                           # of their speed (nobody stops for a vehicle waiting at the slip road end)
END_BRAKE = (2.5, 3.5)     # m/s2: a vehicle on the slip road starts braking for its end when
                           # stopping needs the first value, and brakes fully from the second


def _idm1(v: float, v0: float, T: float, gap: float, dv: float) -> float:
    """idm_accel for one vehicle with a leader, in plain floats (much quicker than NumPy for one)."""
    if v0 > 0:
        free = max(A_MAX * (1.0 - (v / v0) ** DELTA), -B_COMF)
    else:
        free = -B_COMF if v > 0 else 0.0
    s_star = S0 + max(0.0, v * T + v * dv / (2.0 * math.sqrt(A_MAX * B_COMF)))
    return free - A_MAX * (s_star / max(gap, 0.01)) ** 2


def mergers(sim) -> np.ndarray:
    """Rows still waiting to merge (on the slip road, not yet moving sideways)."""
    return np.array(sorted(i for i, want in sim.want.items()
                           if want == MERGE_INTO and sim.path[i] == sim.dead), dtype=int)


def end_brake(sim, rows: np.ndarray, x) -> np.ndarray:
    """Braking for the end of the slip road, only when it is needed. Near the end (or at a
    stop there) the normal rule for a still obstacle (no closing-speed term) holds the vehicle."""
    v = sim.v[rows]
    dist = sim.end_x - x[rows] - sim.half[rows]
    need = v * v / (2 * np.maximum(dist, 0.05))
    lo, hi = END_BRAKE
    late = np.where(need > lo, -need * np.clip((need - lo) / (hi - lo), 0.0, 1.0), np.inf)
    hold = idm_accel(v, sim.v0[rows], sim.T[rows], dist + S0, 0.0)
    return np.minimum(late, hold)


def fit_in(sim, rows: np.ndarray, x, acc, index) -> None:
    """Near the merge zone a merging vehicle drops in behind the lane 1 vehicle just ahead of
    it, and (with courtesy) the lane 1 vehicle just behind it eases off."""
    lane = sim.pid.get(MERGE_INTO)
    if lane is None:
        return
    order = index.rows[index.lanes == lane]          # front first
    if not order.size:
        return
    xs = x[order]
    for i in rows:
        if x[i] < sim.zone[0] - MERGE_LOOK:
            continue
        n_ahead = int(np.count_nonzero(xs >= x[i]))
        vi = sim.v[i]
        if n_ahead:
            j = order[n_ahead - 1]
            a = _idm1(vi, sim.v0[i], sim.T[i], sim._gap(x, i, j), vi - sim.v[j])
            acc[i] = min(acc[i], max(a, -FIT_DECEL))
        if sim.courtesy and n_ahead < order.size:
            k = order[n_ahead]
            vk = sim.v[k]
            if vi >= YIELD_SPEED_SHARE * vk:
                a = _idm1(vk, sim.v0[k], sim.T[k], sim._gap(x, k, i), vk - vi)
                acc[k] = min(acc[k], max(a, -COURTESY_DECEL))
