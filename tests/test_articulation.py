"""Cab and trailer poses of articulated vehicles, worked out from the simulated poses."""
from __future__ import annotations

import math
from pathlib import Path

import numpy as np
import pytest

from vidkit.articulation import CAB_LEN, HITCH_GAP, part_poses, parts

L = 16.5


def _straight(frames=60, v=0.5, y=-8.0, h=0.0):
    pos = np.zeros((frames, 3))
    pos[:, 0] = np.arange(frames) * v * math.cos(h)
    pos[:, 1] = y + np.arange(frames) * v * math.sin(h)
    pos[:, 2] = h
    return pos


def _arc(frames=200, radius=30.0, v=0.5):
    """Driving anticlockwise round a circle: heading turns left all the time."""
    a = np.arange(frames) * v / radius - math.pi / 2
    pos = np.zeros((frames, 3))
    pos[:, 0], pos[:, 1] = radius * np.cos(a), radius * np.sin(a)
    pos[:, 2] = a + math.pi / 2
    return pos


def test_only_articulated_vehicles_have_a_trailer():
    assert [p.name for p in parts("articulated_truck", L)] == ["cab", "trailer"]
    assert [p.name for p in parts("tanker", L)] == ["cab", "trailer"]
    for vtype in ("car", "rigid_truck", "danfo", "okada", "keke"):
        assert [p.name for p in parts(vtype, 6.0)] == ["body"]
    cab, trailer = parts("articulated_truck", L)
    assert cab.length + HITCH_GAP + trailer.length == pytest.approx(L)


def test_a_rigid_vehicle_uses_the_simulated_pose():
    pos = _straight()
    (body,) = part_poses("car", 4.5, pos)
    assert np.array_equal(body, pos)


def test_trailer_runs_straight_on_a_straight_road():
    pos = _straight(h=0.3)
    cab, trailer = part_poses("articulated_truck", L, pos)
    assert np.allclose(trailer[:, 2], 0.3)
    assert np.allclose(cab[:, 2], 0.3)
    # Together the cab and trailer cover the simulated body, front to back.
    d = np.array([math.cos(0.3), math.sin(0.3)])
    front = pos[:, :2] + d * L / 2
    rear = pos[:, :2] - d * L / 2
    tl = L - CAB_LEN - HITCH_GAP
    assert np.allclose(cab[:, :2] + d * CAB_LEN / 2, front)
    assert np.allclose(trailer[:, :2] - d * tl / 2, rear)


def test_trailer_bends_on_a_circle_and_cuts_inside():
    pos = _arc(400)
    cab, trailer = part_poses("articulated_truck", L, pos)
    later = slice(250, -40)    # well into the bend, before the trail runs out
    bend = cab[later, 2] - trailer[later, 2]
    assert (bend > math.radians(10)).all(), "the trailer must point outward of the cab on a left bend"
    assert (bend < math.radians(45)).all()
    # The cab rides on the circle the body centre drives; the trailer's middle cuts inside it.
    assert np.allclose(np.hypot(cab[later, 0], cab[later, 1]), 30.0, atol=0.1)
    r = np.hypot(trailer[later, 0], trailer[later, 1])
    assert (r < 30.0 - 0.5).all() and (r > 30.0 - 3.0).all()


def _join(kit_dir):
    """An articulated truck driving the driver format's join slip road (no merge)."""
    from vidkit.kit import load_kit
    from vidkit.motion import simulate
    from vidkit.scene import Beat, Scene, VehicleSpec
    from vidkit.timing import LineTime, Timeline
    kit = load_kit(kit_dir)
    tl = Timeline("en", [LineTime("a", 0.5, 5.0, Path("a.wav"))], 6.0)
    scene = Scene("t", "driver_training", "straight_road_with_slip_road", 2,
                  [VehicleSpec("hero", "articulated_truck", "hero", "slip_road", None)], None,
                  [Beat("a", 0.0, [{"vehicle": "hero", "do": "cruise", "speed_kmh": 50}], None, [], None)])
    traj = simulate(scene, kit, tl, 30)
    path = kit.layouts["straight_road_with_slip_road"].lane_paths(2)["slip_road"]
    return traj.positions["hero"], path


def _offset(path, xy):
    """Signed distance from the path: positive to the right of travel."""
    s = path.project(*xy)
    px, py = path.point_at(s)
    h = path.heading_at(s)
    return (xy[0] - px) * math.sin(h) - (xy[1] - py) * math.cos(h)


def test_cab_and_trailer_follow_the_join_slip_road():
    """On the sample's join bend the cab and hitch stay on the lane path, the trailer cuts a
    little inside the bend (to the right: the join bends right), and the cab never swings back."""
    drv = Path(__file__).parent.parent / "formats" / "driver_training"
    pos, path = _join(drv)
    cab, trailer = part_poses("articulated_truck", L, pos)
    tl = L - CAB_LEN - HITCH_GAP
    hitch = cab[:, :2] - np.column_stack([np.cos(cab[:, 2]), np.sin(cab[:, 2])]) * (CAB_LEN / 2 + HITCH_GAP)
    frames = range(len(pos))
    cab_off = [abs(_offset(path, cab[f, :2])) for f in frames]
    hitch_off = [abs(_offset(path, hitch[f])) for f in frames]
    trailer_off = [_offset(path, trailer[f, :2]) for f in frames]
    assert max(cab_off) < 0.3
    assert max(hitch_off) < 0.3
    assert 0.1 < max(trailer_off) < 1.0, "the trailer cuts slightly inside the bend"
    assert min(trailer_off) > -0.3, "the trailer never swings outside the lane"
    dh = np.diff(cab[:, 2])
    assert (dh < 1e-6).all(), "the cab turns one way only through the bend"
    assert cab[-1, 2] > -math.radians(1.0), "no swing past straight at the end of the bend"
    assert np.diff(trailer[:, 2]).max() < 1e-6


def test_trailer_runs_off_tracking_out_on_the_straight():
    drv = Path(__file__).parent.parent / "formats" / "driver_training"
    pos, path = _join(drv)
    _, trailer = part_poses("articulated_truck", L, pos)
    assert abs(_offset(path, trailer[-1, :2])) < 0.1
    assert abs(trailer[-1, 2]) < math.radians(1.5)


def test_trailer_stays_put_while_the_truck_is_stopped():
    pos = np.concatenate([_arc(120), np.repeat(_arc(120)[-1:], 30, axis=0)])
    _, trailer = part_poses("articulated_truck", L, pos)
    assert np.allclose(trailer[-30:], trailer[-30])


def test_trailer_bends_during_a_sideways_move_and_straightens_after():
    frames = 400
    pos = _straight(frames=frames, v=0.6)
    u = np.clip((np.arange(frames) - 30) / 60.0, 0.0, 1.0)
    pos[:, 1] += 3.5 * (3 * u * u - 2 * u ** 3)
    pos[1:, 2] = np.arctan2(np.diff(pos[:, 1]), np.diff(pos[:, 0]))
    cab, trailer = part_poses("articulated_truck", L, pos)
    assert np.abs(cab[:, 2] - trailer[:, 2]).max() > math.radians(1)
    assert trailer[-1, 2] == pytest.approx(0.0, abs=1e-3)
    assert trailer[-1, 1] == pytest.approx(pos[-1, 1], abs=1e-2)
