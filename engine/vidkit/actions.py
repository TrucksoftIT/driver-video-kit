"""Movement actions from the scene's beats: checked, timed and put in order."""
from __future__ import annotations

from dataclasses import dataclass

from .errors import VidkitError
from .scene import Scene
from .timing import Timeline, beat_start

# action -> {parameter: default}. None means the parameter is required.
PARAMS: dict[str, dict[str, float | None]] = {
    "cruise": {"speed_kmh": -1.0},   # -1: keep the vehicle's own cruising speed
    "follow": {"headway_s": 1.5},
    "brake": {"to_kmh": 0.0, "decel": 3.0},
    "stop": {},
    "change_lane": {"to": None},
    "merge": {},
    "exit": {},
}


@dataclass(frozen=True)
class Action:
    start: float
    vehicle: str
    do: str
    params: dict[str, float]


def _number(value, what: str, low: float, low_ok: bool) -> float:
    try:
        n = float(value)
    except (TypeError, ValueError):
        raise VidkitError(f"{what} must be a number, not '{value}'.") from None
    if n != n or n < low or (n == low and not low_ok):
        raise VidkitError(f"{what} must be {'at least' if low_ok else 'more than'} {low:g}, not {value}.")
    return n


def _check(raw: dict, vehicles: set[str], scene: Scene, paths: dict, where: str) -> tuple[str, str, dict]:
    vid, do = str(raw.get("vehicle")), raw.get("do")
    if vid not in vehicles:
        raise VidkitError(f"{where}: the vehicle '{vid}' is not in the scene.")
    if do not in PARAMS:
        raise VidkitError(f"{where}: '{do}' for {vid} is not a movement. Use one of: {', '.join(PARAMS)}.")
    what = f"{where}: {do} for {vid}"
    unknown = sorted(set(raw) - {"vehicle", "do"} - set(PARAMS[do]))
    if unknown:
        raise VidkitError(f"{what} has an unknown setting '{unknown[0]}'.")
    params: dict[str, float] = {}
    for key, default in PARAMS[do].items():
        if key not in raw:
            if default is None:
                raise VidkitError(f"{what} needs '{key}'.")
            params[key] = default
        elif key == "to":
            lane = raw[key]
            if isinstance(lane, bool) or not isinstance(lane, int) or not 1 <= lane <= scene.lanes:
                raise VidkitError(f"{what} needs 'to' to be a lane from 1 to {scene.lanes}, not '{lane}'.")
            params[key] = lane
        else:
            params[key] = _number(raw[key], f"{what}: '{key}'", 0.0, key == "to_kmh" or key == "speed_kmh")
    if do == "exit" and "exit" not in paths:
        raise VidkitError(f"{what}: vehicle {vid} cannot exit. Layout '{scene.layout}' has no exit path.")
    if do == "merge" and "slip_road" not in paths:
        raise VidkitError(f"{what}: vehicle {vid} cannot merge. Layout '{scene.layout}' has no slip road.")
    return vid, do, params


def schedule(scene: Scene, timeline: Timeline, paths: dict) -> list[Action]:
    """Every action with its start time, in the order they happen."""
    vehicles = {v.id for v in scene.vehicles}
    timed = []
    for b, beat in enumerate(scene.beats):
        start = beat_start(timeline, beat)
        for a, raw in enumerate(beat.actions):
            vid, do, params = _check(raw, vehicles, scene, paths, f"Beat on line {beat.line}")
            timed.append((start, b, a, Action(start, vid, do, params)))
    timed.sort(key=lambda item: item[:3])
    return [item[3] for item in timed]
