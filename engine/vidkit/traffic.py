"""Who is on the road at the start: the scene's own vehicles and the background
traffic, placed from a seed."""
from __future__ import annotations

import random
from typing import NamedTuple

from .errors import VidkitError
from .idm import S0, equilibrium_speed
from .scene import Scene, TrafficSpec

SPACING = {"light": 60.0, "medium": 35.0, "heavy": 22.0}  # metres, front to front
JITTER = 0.04            # each vehicle moves up to 4% of the spacing either way
LANE_OFFSET = 1.0        # lanes are shifted by up to one spacing so they do not line up
EXTRA_UPSTREAM = 100.0   # metres of queue beyond what drives in during the video
MAX_UPSTREAM = 3000.0
# Background traffic colours, picked per vehicle from the seed: about half white, the rest
# dark or light grey, like the reference. A format without traffic_2 or traffic_3 draws those
# vehicles in traffic_1 (the renderer falls back).
COLOURS = ("traffic_1", "traffic_1", "traffic_2", "traffic_3")


def traffic_colours(seed: int, count: int) -> list[str]:
    """The colour name of each background vehicle t1, t2, ... (same seed, same colours). Uses its
    own random stream, so the colours never move the traffic."""
    rng = random.Random(f"traffic-colours-{seed}")
    return [rng.choice(COLOURS) for _ in range(count)]


def background_type(vehicle_types: dict[str, float]) -> str:
    """Background traffic is cars; a kit without cars uses its shortest vehicle."""
    if "car" in vehicle_types:
        return "car"
    return min(vehicle_types, key=lambda t: (vehicle_types[t], t))


def upstream_length(spec: TrafficSpec, length: float, total: float) -> float:
    """How far behind x = 0 to queue traffic so the road never runs empty."""
    v = equilibrium_speed(SPACING[spec.density] - length, spec.speed_kmh / 3.6)
    return min(v * total + EXTRA_UPSTREAM, MAX_UPSTREAM)


def spawn_traffic(spec: TrafficSpec, lanes: list[str], road_end_x: float, upstream: float,
                  length: float, named: list[tuple[str, float, float]]) -> list[tuple[str, str, float]]:
    """Return (id, lane, x) for each background vehicle, ids t1, t2, ... in spawn order.

    Lanes are filled one at a time from the far end of the road back to -upstream.
    named holds (lane, x, half length) of the scene's own vehicles; no background vehicle
    starts closer to them than 60% of the spacing (and never closer than the minimum gap).
    """
    rng = random.Random(spec.seed)
    spacing = SPACING[spec.density]
    half = length / 2
    out: list[tuple[str, str, float]] = []
    for lane in lanes:
        x = road_end_x - rng.uniform(0.0, LANE_OFFSET) * spacing
        while x >= -upstream:
            xc = x + rng.uniform(-JITTER, JITTER) * spacing
            if all(abs(xc - nx) >= max(0.6 * spacing, half + nh + S0)
                   for nl, nx, nh in named if nl == lane):
                out.append((f"t{len(out) + 1}", lane, xc))
            x -= spacing
    return out


class Start(NamedTuple):
    id: str
    type: str
    colour: str
    half: float   # half the vehicle length, metres
    path: str
    s: float      # distance along the path, metres


def _start(spec, scene: Scene, paths: dict) -> tuple[str, float]:
    """left_edge: x = 0 in the vehicle's lane (default lane 1). A start that names a path
    (such as slip_road) is the beginning of that path."""
    if spec.start == "left_edge":
        lane = 1 if spec.lane is None else spec.lane
        if isinstance(lane, bool) or not isinstance(lane, int) or not 1 <= lane <= scene.lanes:
            raise VidkitError(f"Vehicle {spec.id} has lane {lane}. Use a lane from 1 to {scene.lanes}.")
        p = paths[f"lane_{lane}"]
        return f"lane_{lane}", p.project(0.0, p.points[0][1])
    if spec.start in paths:
        return spec.start, 0.0
    raise VidkitError(f"Vehicle {spec.id}: the start '{spec.start}' has no path in layout '{scene.layout}'.")


def place_vehicles(scene: Scene, lengths: dict[str, float], paths: dict, total: float) -> list[Start]:
    """The scene's own vehicles (in scene order), then background traffic t1, t2, ..."""
    out: list[Start] = []
    named: list[tuple[str, float, float]] = []
    for spec in scene.vehicles:
        if spec.type not in lengths:
            raise VidkitError(f"Vehicle {spec.id} has the type '{spec.type}', which is not in the kit.")
        path, s = _start(spec, scene, paths)
        half, x = lengths[spec.type] / 2, paths[path].point_at(s)[0]
        if any(lane == path and abs(ox - x) < half + oh + S0 for lane, ox, oh in named):
            raise VidkitError(f"Vehicle {spec.id} starts on top of another vehicle in {path}.")
        named.append((path, x, half))
        out.append(Start(spec.id, spec.type, spec.colour, half, path, s))
    if scene.traffic is not None:
        kind = background_type(lengths)
        lanes = [f"lane_{k}" for k in range(1, scene.lanes + 1)]
        end = max(paths[n].points[-1][0] for n in lanes)
        up = upstream_length(scene.traffic, lengths[kind], total)
        spawned = spawn_traffic(scene.traffic, lanes, end, up, lengths[kind], named)
        for (vid, lane, x), colour in zip(spawned, traffic_colours(scene.traffic.seed, len(spawned))):
            p = paths[lane]
            out.append(Start(vid, kind, colour, lengths[kind] / 2, lane, p.project(x, p.point_at(0.0)[1])))
    return out
