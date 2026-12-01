"""Intelligent Driver Model: how hard a vehicle speeds up or brakes behind its leader.

Units are metres and seconds.
"""
from __future__ import annotations

import math

import numpy as np

A_MAX = 1.0        # max acceleration
B_COMF = 2.0       # comfortable deceleration
T_HEADWAY = 1.5    # time headway
S0 = 2.0           # minimum gap, bumper to bumper
DELTA = 4          # acceleration exponent

MAX_DECEL = 9.0    # hardest braking a vehicle can do (emergency stop on dry tarmac)
SAFE_DECEL = 4.0   # a merge or lane change is safe if nobody must brake harder than this


def idm_accel(v, v0, T, gap=None, dv=0.0):
    """Acceleration at speed v with desired speed v0 and headway T.

    gap is the bumper-to-bumper distance to the leader (None for a free road) and dv is
    v minus the leader's speed. A desired speed of 0 means "hold still". Works on floats
    and on NumPy arrays.
    """
    v, v0 = np.asarray(v, dtype=float), np.asarray(v0, dtype=float)
    going = v0 > 0
    ratio = v / np.where(going, v0, 1.0)
    free = np.where(going, np.maximum(A_MAX * (1.0 - ratio ** DELTA), -B_COMF),
                    np.where(v > 0, -B_COMF, 0.0))
    if gap is None:
        return free[()]
    s_star = S0 + np.maximum(0.0, v * T + v * dv / (2.0 * math.sqrt(A_MAX * B_COMF)))
    return (free - A_MAX * (s_star / np.maximum(gap, 0.01)) ** 2)[()]


def equilibrium_speed(gap: float, v0: float, T: float = T_HEADWAY) -> float:
    """Steady speed at which a vehicle keeps this gap to a leader moving at the same speed."""
    if v0 <= 0 or gap <= S0:
        return 0.0
    lo, hi = 0.0, v0
    for _ in range(60):
        mid = (lo + hi) / 2
        if 1.0 - (mid / v0) ** DELTA - ((S0 + mid * T) / gap) ** 2 > 0:
            lo = mid
        else:
            hi = mid
    return lo
