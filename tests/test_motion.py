import math
from pathlib import Path

import numpy as np
import pytest

from vidkit.errors import VidkitError
from vidkit.geometry import Path2D
from vidkit.kit import load_kit
from vidkit.motion import Trajectories, simulate
from vidkit.scene import Beat, Scene, TrafficSpec, VehicleSpec
from vidkit.timing import LineTime, Timeline

FPS = 10
LANE_W = 3.5
MEDIUM = TrafficSpec("medium", 80.0, 7)


@pytest.fixture
def kit(test_format_dir):
    return load_kit(test_format_dir)


def _timeline(total=20.0):
    lines = [LineTime("a", 0.5, 5.0, Path("a.wav")), LineTime("b", 6.0, 12.0, Path("b.wav"))]
    return Timeline("en", lines, total)


def _beat(line, *actions, at=0.0):
    return Beat(line=line, at=at, actions=list(actions), caption=None, tags=[], highlight=None)


def _scene(layout="straight", lanes=3, vehicles=None, traffic=MEDIUM, beats=()):
    if vehicles is None:
        vehicles = [VehicleSpec("hero", "car", "hero", "left_edge", 1)]
    return Scene("t", "test-format", layout, lanes, vehicles, traffic, list(beats))


def _lane_y(kit, layout, lanes, name):
    return kit.layouts[layout].lane_paths(lanes)[name].point_at(0.0)[1]


def _speed(traj, vid):
    p = traj.positions[vid]
    return np.hypot(np.diff(p[:, 0]), np.diff(p[:, 1])) * traj.fps


def _assert_no_overlap(traj, kit):
    """Vehicles closer sideways than one lane width share a lane (mid lane change counts
    in both). Along x they must never be closer than their summed half-lengths."""
    ids = list(traj.positions)
    pos = np.stack([traj.positions[i] for i in ids])  # (vehicles, frames, 3)
    half = np.array([kit.vehicle_types[traj.types[i]] / 2 for i in ids])
    need = half[:, None] + half[None, :]
    for f in range(pos.shape[1]):
        x, y = pos[:, f, 0], pos[:, f, 1]
        same_lane = np.abs(y[:, None] - y[None, :]) < LANE_W - 1e-6
        np.fill_diagonal(same_lane, False)
        bad = same_lane & (np.abs(x[:, None] - x[None, :]) < need - 1e-6)
        if bad.any():
            a, b = np.argwhere(bad)[0]
            pytest.fail(f"frame {f}: {ids[a]} and {ids[b]} overlap at x {x[a]:.2f} / {x[b]:.2f}")


# ---- Path2D -------------------------------------------------------------

def test_path_length_point_and_heading():
    p = Path2D([(0, 0), (3, 4), (3, 10)])
    assert p.length == pytest.approx(11.0)
    assert p.point_at(2.5) == pytest.approx((1.5, 2.0))
    assert p.point_at(8.0) == pytest.approx((3.0, 7.0))
    assert p.heading_at(1.0) == pytest.approx(math.atan2(4, 3))
    assert p.heading_at(9.0) == pytest.approx(math.pi / 2)


def test_path_extends_straight_past_both_ends():
    p = Path2D([(0, 1), (10, 1)])
    assert p.point_at(-5.0) == pytest.approx((-5.0, 1.0))
    assert p.point_at(15.0) == pytest.approx((15.0, 1.0))
    assert p.project(12.0, 3.0) == pytest.approx(12.0)


def test_path_needs_two_distinct_points():
    with pytest.raises(VidkitError):
        Path2D([(0, 0)])
    with pytest.raises(VidkitError):
        Path2D([(0, 0), (0, 0)])


# ---- test kit layouts ---------------------------------------------------

def test_straight_lanes_are_numbered_from_the_verge(kit):
    paths = kit.layouts["straight"].lane_paths(3)
    assert sorted(paths) == ["lane_1", "lane_2", "lane_3"]
    ys = [paths[f"lane_{k}"].point_at(0.0)[1] for k in (1, 2, 3)]
    assert ys[0] < ys[1] < ys[2] < 0  # keep right: travel lanes in the lower half
    assert ys[1] - ys[0] == pytest.approx(LANE_W)
    assert paths["lane_1"].length == pytest.approx(300.0)


def test_slip_road_runs_below_lane_1_and_ends_in_the_merge_zone(kit):
    layout = kit.layouts["straight_with_slip"]
    paths = layout.lane_paths(3)
    y1 = paths["lane_1"].point_at(0.0)[1]
    slip = paths["slip_road"]
    end_x, end_y = slip.point_at(slip.length)
    assert end_x == pytest.approx(180.0)
    assert end_y == pytest.approx(y1 - LANE_W)
    assert all(y < y1 - LANE_W + 1e-9 for _, y in slip.points)
    x0, _, x1, _ = layout.highlights["merge_zone"]
    assert (x0, x1) == (120.0, 180.0)


# ---- simulate -----------------------------------------------------------

def test_output_shape_and_ids(kit):
    tl = _timeline()
    traj = simulate(_scene(), kit, tl, FPS)
    assert isinstance(traj, Trajectories)
    assert traj.fps == FPS
    frames = math.ceil(tl.total * FPS)
    assert "hero" in traj.positions and "t1" in traj.positions
    traffic = [k for k in traj.positions if k != "hero"]
    assert traffic == [f"t{n}" for n in range(1, len(traffic) + 1)]
    for arr in traj.positions.values():
        assert arr.shape == (frames, 3)
    assert traj.positions["hero"][0, 0] == pytest.approx(0.0)
    assert traj.positions["hero"][0, 1] == pytest.approx(_lane_y(kit, "straight", 3, "lane_1"))
    assert traj.types["hero"] == "car" and traj.colours["hero"] == "hero"


def test_same_input_gives_identical_arrays(kit):
    beats = [_beat("b", {"vehicle": "hero", "do": "stop"})]
    a = simulate(_scene(beats=beats), kit, _timeline(), FPS)
    b = simulate(_scene(beats=beats), kit, _timeline(), FPS)
    assert list(a.positions) == list(b.positions)
    for k in a.positions:
        assert np.array_equal(a.positions[k], b.positions[k])


def test_different_seed_gives_different_traffic(kit):
    a = simulate(_scene(traffic=TrafficSpec("medium", 80.0, 7)), kit, _timeline(), FPS)
    b = simulate(_scene(traffic=TrafficSpec("medium", 80.0, 8)), kit, _timeline(), FPS)
    assert not np.array_equal(a.positions["t1"], b.positions["t1"])


def test_heavier_traffic_has_more_vehicles(kit):
    counts = [len(simulate(_scene(traffic=TrafficSpec(d, 80.0, 7)), kit, _timeline(4.0), FPS).positions)
              for d in ("light", "medium", "heavy")]
    assert counts[0] < counts[1] < counts[2]


def test_brake_spreads_back_through_the_followers_in_order(kit):
    tl = _timeline(25.0)
    traj = simulate(_scene(beats=[_beat("a", {"vehicle": "hero", "do": "stop"})]), kit, tl, FPS)
    y1 = _lane_y(kit, "straight", 3, "lane_1")
    behind = [(p[0, 0], k) for k, p in traj.positions.items()
              if k != "hero" and abs(p[0, 1] - y1) < 0.01 and p[0, 0] < 0]
    followers = [k for _, k in sorted(behind, reverse=True)[:3]]
    assert len(followers) == 3
    times = []
    for k in followers:
        v = _speed(traj, k)
        times.append(int(np.argmax(v <= v.min() + 0.3)))
    assert times[0] < times[1] < times[2], (followers, times)
    assert _speed(traj, "hero")[-1] < 0.01
    _assert_no_overlap(traj, kit)


def test_all_traffic_moves_right_in_the_lower_half(kit):
    traj = simulate(_scene(beats=[_beat("a", {"vehicle": "hero", "do": "stop"})]), kit, _timeline(), FPS)
    for k, p in traj.positions.items():
        assert (np.diff(p[:, 0]) >= -1e-9).all(), k
        assert (p[:, 1] < 0).all(), k
        assert (np.abs(p[:, 2]) < math.pi / 2).all(), k


def test_a_vehicle_stopped_at_the_slip_road_end_waits_for_a_gap(kit):
    """Lane 1 traffic makes room only for a merging vehicle that keeps a fair speed. A vehicle
    already stopped at the end of the slip road gets no help, so in heavy traffic it waits."""
    tl = _timeline(30.0)
    scene = _scene(layout="straight_with_slip", traffic=TrafficSpec("heavy", 80.0, 3),
                   vehicles=[VehicleSpec("hero", "car", "hero", "slip_road", None)],
                   beats=[_beat("b", {"vehicle": "hero", "do": "merge"}, at=14.0)])  # at 20 s, stopped by then
    traj = simulate(scene, kit, tl, FPS)
    hero = traj.positions["hero"]
    y1 = _lane_y(kit, "straight_with_slip", 3, "lane_1")
    assert _speed(traj, "hero")[int(20.0 * FPS)] < 0.05
    assert (hero[:, 1] < y1 - LANE_W + 1e-6).all()  # never left the slip road
    assert 180.0 - 2.25 - 1.0 <= hero[-1, 0] <= 180.0 - 2.25 + 1e-6
    assert _speed(traj, "hero")[-1] < 0.01
    assert traj.unfinished == {"hero": "merge"}
    _assert_no_overlap(traj, kit)


def test_lane_1_traffic_eases_off_to_let_a_moving_vehicle_merge(kit):
    """A merging vehicle that keeps moving fits in: the lane 1 vehicle behind it brakes gently
    (at most COURTESY_DECEL beyond what its own following needs) and the merge completes."""
    from vidkit.merging import COURTESY_DECEL
    tl = _timeline(30.0)
    scene = _scene(layout="straight_with_slip", traffic=TrafficSpec("heavy", 80.0, 3),
                   vehicles=[VehicleSpec("hero", "car", "hero", "slip_road", None)],
                   beats=[_beat("a", {"vehicle": "hero", "do": "merge"})])
    traj = simulate(scene, kit, tl, FPS)
    hero = traj.positions["hero"]
    y1 = _lane_y(kit, "straight_with_slip", 3, "lane_1")
    assert hero[-1, 1] == pytest.approx(y1)
    joined = int(np.argmax(hero[:, 1] > y1 - LANE_W + 1e-6))
    assert 120.0 - 1e-6 <= hero[joined, 0] <= 180.0
    assert traj.unfinished == {}
    worst = 0.0
    for vid in traj.positions:
        if vid != "hero":
            decel = -np.diff(_speed(traj, vid)) * FPS
            worst = max(worst, decel.max())
    assert worst < COURTESY_DECEL + 0.2   # measured 2.0 m/s2: no emergency braking in lane 1
    _assert_no_overlap(traj, kit)


def test_without_courtesy_heavy_traffic_can_refuse_a_moving_merger(kit):
    """courtesy: off: nobody in lane 1 makes room, so in heavy traffic the same merge never happens."""
    tl = _timeline(30.0)
    scene = _scene(layout="straight_with_slip", traffic=TrafficSpec("heavy", 80.0, 3, courtesy=False),
                   vehicles=[VehicleSpec("hero", "car", "hero", "slip_road", None)],
                   beats=[_beat("a", {"vehicle": "hero", "do": "merge"})])
    traj = simulate(scene, kit, tl, FPS)
    y1 = _lane_y(kit, "straight_with_slip", 3, "lane_1")
    assert (traj.positions["hero"][:, 1] < y1 - LANE_W + 1e-6).all()
    assert traj.unfinished == {"hero": "merge"}
    _assert_no_overlap(traj, kit)


def test_courtesy_is_read_from_the_traffic_item(tmp_path):
    from vidkit.scene import load_scene
    base = ("format: f\nlayout: straight\nlanes: 2\nvehicles:\n"
            "  - traffic: light\n    speed_kmh: 50\n    seed: 1\n")
    for text, want in (("", True), ("    courtesy: off\n", False), ("    courtesy: on\n", True),
                       ('    courtesy: "off"\n', False)):
        (tmp_path / "s.yaml").write_text(base + text, encoding="utf-8")
        assert load_scene(tmp_path / "s.yaml").traffic.courtesy is want
    (tmp_path / "s.yaml").write_text(base + "    courtesy: sometimes\n", encoding="utf-8")
    with pytest.raises(VidkitError, match="courtesy.*on or off"):
        load_scene(tmp_path / "s.yaml")


def test_unfinished_moves_are_reported(kit):
    """A lane change that has not finished by the last frame is listed in unfinished."""
    tl = _timeline(6.5)
    scene = _scene(traffic=None, beats=[_beat("b", {"vehicle": "hero", "do": "change_lane", "to": 2})])
    traj = simulate(scene, kit, tl, FPS)
    assert traj.unfinished == {"hero": "change_lane"}
    done = simulate(scene, kit, _timeline(12.0), FPS)
    assert done.unfinished == {}


def test_merge_with_a_safe_gap_joins_lane_1_smoothly(kit):
    tl = _timeline(30.0)
    scene = _scene(layout="straight_with_slip", traffic=TrafficSpec("light", 80.0, 1),
                   vehicles=[VehicleSpec("hero", "car", "hero", "slip_road", None)],
                   beats=[_beat("a", {"vehicle": "hero", "do": "merge"})])
    traj = simulate(scene, kit, tl, FPS)
    hero = traj.positions["hero"]
    y1 = _lane_y(kit, "straight_with_slip", 3, "lane_1")
    assert hero[-1, 1] == pytest.approx(y1)
    joined = int(np.argmax(hero[:, 1] > y1 - LANE_W + 1e-6))
    assert 120.0 <= hero[joined, 0] <= 180.0
    assert np.abs(np.diff(hero[:, 1])).max() < LANE_W / (2.0 * FPS) * 1.6  # sideways over 2 s
    _assert_no_overlap(traj, kit)


def test_merge_with_no_traffic_joins_in_the_merge_zone(kit):
    scene = _scene(layout="straight_with_slip", traffic=None,
                   vehicles=[VehicleSpec("hero", "car", "hero", "slip_road", None)],
                   beats=[_beat("a", {"vehicle": "hero", "do": "merge"})])
    traj = simulate(scene, kit, _timeline(), FPS)
    hero = traj.positions["hero"]
    y1 = _lane_y(kit, "straight_with_slip", 3, "lane_1")
    assert hero[-1, 1] == pytest.approx(y1)
    joined = int(np.argmax(hero[:, 1] > y1 - LANE_W + 1e-6))
    assert 120.0 <= hero[joined, 0] <= 125.0


def test_vehicle_without_merge_stops_at_the_slip_road_end(kit):
    scene = _scene(layout="straight_with_slip", traffic=None,
                   vehicles=[VehicleSpec("hero", "car", "hero", "slip_road", None)])
    traj = simulate(scene, kit, _timeline(), FPS)
    assert traj.positions["hero"][-1, 0] == pytest.approx(180.0 - 2.25, abs=0.5)


def test_change_lane_moves_sideways_over_two_seconds(kit):
    scene = _scene(traffic=None, beats=[_beat("a", {"vehicle": "hero", "do": "change_lane", "to": 2})])
    traj = simulate(scene, kit, _timeline(), FPS)
    hero = traj.positions["hero"]
    y1, y2 = (_lane_y(kit, "straight", 3, n) for n in ("lane_1", "lane_2"))
    t0 = round(0.5 * FPS)
    assert hero[t0, 1] == pytest.approx(y1)
    assert y1 < hero[t0 + FPS, 1] < y2  # halfway through
    assert hero[t0 + FPS, 2] > 0  # heading turns toward the new lane
    assert hero[t0 + 2 * FPS + 1, 1] == pytest.approx(y2)
    assert (np.diff(hero[:, 1]) >= -1e-9).all()


def test_cruise_sets_the_speed(kit):
    scene = _scene(traffic=None, beats=[_beat("a", {"vehicle": "hero", "do": "cruise", "speed_kmh": 36})])
    traj = simulate(scene, kit, _timeline(), FPS)
    assert _speed(traj, "hero")[-1] == pytest.approx(10.0, abs=0.2)


def test_exit_without_an_exit_path_names_the_vehicle(kit):
    scene = _scene(beats=[_beat("a", {"vehicle": "hero", "do": "exit"})])
    with pytest.raises(VidkitError, match="hero"):
        simulate(scene, kit, _timeline(), FPS)


def test_unknown_action_parameter_is_an_error(kit):
    scene = _scene(beats=[_beat("a", {"vehicle": "hero", "do": "brake", "force": 2})])
    with pytest.raises(VidkitError, match="force"):
        simulate(scene, kit, _timeline(), FPS)


def test_change_lane_needs_a_valid_lane(kit):
    scene = _scene(beats=[_beat("a", {"vehicle": "hero", "do": "change_lane", "to": 9})])
    with pytest.raises(VidkitError, match="lane"):
        simulate(scene, kit, _timeline(), FPS)


def test_two_vehicles_cannot_start_in_the_same_place(kit):
    vehicles = [VehicleSpec("hero", "car", "hero", "left_edge", 1), VehicleSpec("van", "car", "traffic_1", "left_edge", 1)]
    with pytest.raises(VidkitError, match="van"):
        simulate(_scene(vehicles=vehicles), kit, _timeline(), FPS)
