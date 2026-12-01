"""The driver_training format: its kit, its style and its sample lesson."""
from __future__ import annotations

import colorsys
import math
from pathlib import Path

import pytest

from vidkit.checker import check_scene
from vidkit.kit import load_kit
from vidkit.scene import Beat, Scene, VehicleSpec, load_scene
from vidkit.script import load_script
from vidkit.style import load_style

FORMAT = Path(__file__).parent.parent / "formats" / "driver_training"
SAMPLE = FORMAT / "examples" / "sample"
LAYOUTS = ("straight_road", "straight_road_with_slip_road", "straight_road_with_exit_slip")
LENGTHS = {"car": 4.5, "rigid_truck": 9.0, "articulated_truck": 16.5, "tanker": 16.5, "danfo": 6.0, "okada": 2.0,
           "keke": 3.0}
STEP = 0.25        # metres between sampled points along a path
MAX_JUMP = 0.5     # metres: no two neighbouring samples further apart than this
MAX_TURN = math.radians(15)   # largest bend between two path segments
MAX_HEADING = math.radians(50)  # the engine measures gaps along x, so paths must keep going right


@pytest.fixture(scope="module")
def kit():
    return load_kit(FORMAT)


@pytest.fixture(scope="module")
def style():
    return load_style(FORMAT)


def _cases(kit):
    for name in LAYOUTS:
        layout = kit.layouts[name]
        for lanes in sorted(layout.lane_counts):
            yield name, layout, lanes


def _frame(layout, lanes, aspect=16 / 9):
    cx, cy, w = layout.view(lanes)
    h = w / aspect
    return cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2


# ---- the kit ---------------------------------------------------------------

def test_kit_loads_with_the_layouts_and_vocabulary(kit):
    assert set(LAYOUTS) <= set(kit.layouts)
    assert kit.vehicle_types == LENGTHS
    assert kit.actions == {"cruise", "follow", "brake", "stop", "change_lane", "merge", "exit"}
    assert kit.extras == {"arrow", "gap_bracket", "speed_tag", "tick", "cross", "blind_spots", "stopping_distance"}


def test_starts_and_highlights(kit):
    assert kit.layouts["straight_road"].starts == {"left_edge"}
    slip = kit.layouts["straight_road_with_slip_road"]
    assert slip.starts == {"left_edge", "slip_road"}
    assert {"merge_zone", "slip_road_end"} <= set(slip.highlights)
    assert "exit_zone" in kit.layouts["straight_road_with_exit_slip"].highlights
    for name, layout, lanes in _cases(kit):
        for hl, (x0, y0, x1, y1) in layout.highlights.items():
            assert x1 > x0 and y1 > y0, f"{name} {hl} must run from low to high corner"


def test_path_names_follow_the_motion_rules(kit):
    for name, layout, lanes in _cases(kit):
        paths = layout.lane_paths(lanes)
        expected = {f"lane_{k}" for k in range(1, lanes + 1)}
        if name == "straight_road_with_slip_road":
            expected.add("slip_road")
        if name == "straight_road_with_exit_slip":
            expected.add("exit")
        assert set(paths) == expected, name
        for start in layout.starts - {"left_edge"}:
            assert start in paths


def test_every_path_is_continuous_and_smooth(kit):
    for name, layout, lanes in _cases(kit):
        for pname, path in layout.lane_paths(lanes).items():
            where = f"{name} ({lanes} lanes) {pname}"
            n = int(path.length / STEP) + 1
            pts = [path.point_at(i * STEP) for i in range(n + 1)]
            for a, b in zip(pts, pts[1:]):
                assert math.dist(a, b) <= MAX_JUMP, where
            heads = [math.atan2(y1 - y0, x1 - x0) for (x0, y0), (x1, y1) in zip(path.points, path.points[1:])]
            for h0, h1 in zip(heads, heads[1:]):
                assert abs(h1 - h0) <= MAX_TURN, f"{where} bends too sharply"
            assert all(abs(h) <= MAX_HEADING for h in heads), f"{where} turns too far from the road"


def test_slip_roads_have_no_kink(kit):
    """The straight approach meets the bend at the bend's own angle: no turn sharper than one
    bend step (3 degrees) anywhere on the slip road or the exit."""
    for name, layout, lanes in _cases(kit):
        for pname, path in layout.lane_paths(lanes).items():
            if pname.startswith("lane_"):
                continue
            heads = [math.atan2(y1 - y0, x1 - x0) for (x0, y0), (x1, y1) in zip(path.points, path.points[1:])]
            turns = [abs(h1 - h0) for h0, h1 in zip(heads, heads[1:])]
            assert max(turns) <= math.radians(3.0) + 1e-6, f"{name} {pname}: kink of {math.degrees(max(turns)):.1f} deg"


def test_traffic_keeps_right(kit):
    """Travel is left to right, so the lanes sit below the centre line (y = 0), lane 1 lowest.
    Slip roads join or leave on the left of lane 1 as seen by the driver: below it."""
    for name, layout, lanes in _cases(kit):
        paths = layout.lane_paths(lanes)
        ys = [paths[f"lane_{k}"].point_at(0.0)[1] for k in range(1, lanes + 1)]
        assert all(y < 0 for y in ys), name
        assert ys == sorted(ys), f"{name}: lane 1 must be the lowest"
        for pname in ("slip_road", "exit"):
            if pname in paths:
                assert max(y for _, y in paths[pname].points) <= ys[0] - 3.0, f"{name} {pname}"


def test_merge_zone_sits_on_the_slip_road(kit):
    layout = kit.layouts["straight_road_with_slip_road"]
    for lanes in layout.lane_counts:
        slip = layout.lane_paths(lanes)["slip_road"]
        x0, y0, x1, y1 = layout.highlights["merge_zone"]
        end_x, end_y = slip.points[-1]
        assert x0 < x1 <= end_x + 1e-9
        assert y0 < end_y < y1


def test_every_view_fits_the_frame(kit):
    """The camera shows the whole road width, every highlight, and lets vehicles drive in."""
    for name, layout, lanes in _cases(kit):
        fx0, fy0, fx1, fy1 = _frame(layout, lanes)
        where = f"{name} ({lanes} lanes)"
        paths = layout.lane_paths(lanes)
        for pname, path in paths.items():
            if pname.startswith("lane_"):
                y = path.point_at(0.0)[1]
                assert fy0 + 2 < y < fy1 - 2, where
        assert fy1 - 2 > 0, f"{where}: the top edge of the road is off screen"
        for hl, (x0, y0, x1, y1) in layout.highlights.items():
            assert fx0 <= x0 and x1 <= fx1 and fy0 <= y0 and y1 <= fy1, f"{where}: {hl} is off screen"
        # left_edge vehicles start at x = 0, inside the left edge of the view.
        assert fx0 < -2.0 < 0.0 < fx1
        if "slip_road" in paths:
            sx, sy = paths["slip_road"].points[0]
            assert not (fx0 <= sx <= fx1 and fy0 <= sy <= fy1), f"{where}: slip road starts on screen"
        # A car is easy to see: at least 5% of the frame width.
        assert LENGTHS["car"] / (fx1 - fx0) >= 0.05, where


def test_lane_1_and_the_slip_roads_stay_put_when_lanes_are_added(kit):
    """Highlights are fixed boxes (the engine gives them no lane count), so lane 1, the slip road
    and the exit sit in the same place for every lane count; extra lanes are added on top."""
    for name in LAYOUTS:
        layout = kit.layouts[name]
        seen = [layout.lane_paths(n) for n in sorted(layout.lane_counts)]
        for paths in seen[1:]:
            for pname in ("lane_1", "slip_road", "exit"):
                if pname in paths:
                    assert paths[pname].points == seen[0][pname].points, f"{name} {pname}"


def test_draw_returns_a_mobject(kit, style):
    from manim import Mobject
    for name, layout, lanes in _cases(kit):
        assert isinstance(layout.draw(style, lanes), Mobject), name


# ---- the style -------------------------------------------------------------

def test_style_has_the_colour_roles_and_font(style):
    for role in ("hero", "traffic_1", "traffic_2", "traffic_3", "road", "verge", "line", "card", "card_text",
                 "highlight", "callout"):
        assert role in style.colours, role
    r, g, b = (int(style.colours["hero"][i:i + 2], 16) / 255 for i in (1, 3, 5))
    h, s, v = colorsys.rgb_to_hsv(r, g, b)
    assert 0.04 < h < 0.12 and s > 0.6 and v > 0.8, "hero must be orange"
    assert style.font_path.is_file()
    assert (style.font_path.parent / "OFL.txt").is_file()
    assert (style.width, style.height) == (1920, 1080)


def test_style_ships_the_chosen_voices(style):
    """spikes/voice/DECISION.md: Piper for English, a person's recordings for Pidgin.
    Golden frames swap in the silent voice themselves."""
    assert style.voice["en"] == {"engine": "piper", "speaker": "en_US-ljspeech-high"}
    assert style.voice["pcm"]["engine"] == "recorded"


# ---- the sample lesson -----------------------------------------------------

def test_check_scene_passes_the_sample(kit, style):
    scene = load_scene(SAMPLE / "scene.yaml")
    script = load_script(SAMPLE / "script.md")
    assert check_scene(scene, script, style, kit) == []
    assert scene.layout == "straight_road_with_slip_road"
    hero = next(v for v in scene.vehicles if v.id == "hero")
    assert (hero.start, hero.colour) == ("slip_road", "hero")
    assert "truck" in hero.type
    assert script.pcm_approved_by == "format sample"


def _sim(kit, layout, vehicles, beats, total=14.0):
    from vidkit.motion import simulate
    from vidkit.timing import LineTime, Timeline
    tl = Timeline("en", [LineTime("a", 0.5, total - 1.0, Path("a.wav"))], total)
    scene = Scene("t", "driver_training", layout, 2, vehicles, None, beats)
    return simulate(scene, kit, tl, 10)


def test_a_vehicle_on_the_slip_road_merges_inside_the_view(kit):
    layout = kit.layouts["straight_road_with_slip_road"]
    traj = _sim(kit, "straight_road_with_slip_road",
                [VehicleSpec("hero", "rigid_truck", "hero", "slip_road", None)],
                [Beat("a", 0.0, [{"vehicle": "hero", "do": "merge"}], None, [], None)])
    pos = traj.positions["hero"]
    lane_1 = layout.lane_paths(2)["lane_1"].point_at(0.0)[1]
    fx0, _, fx1, _ = _frame(layout, 2)
    arrived = [i for i in range(len(pos)) if abs(pos[i, 1] - lane_1) < 0.05]
    assert arrived, "the hero never reached lane 1"
    assert fx0 < pos[arrived[0], 0] < fx1, "the merge must finish on screen"


def test_a_vehicle_can_leave_by_the_exit(kit):
    layout = kit.layouts["straight_road_with_exit_slip"]
    traj = _sim(kit, "straight_road_with_exit_slip",
                [VehicleSpec("hero", "car", "hero", "left_edge", 1)],
                [Beat("a", 0.0, [{"vehicle": "hero", "do": "exit"}], None, [], None)])
    pos = traj.positions["hero"]
    lane_1 = layout.lane_paths(2)["lane_1"].point_at(0.0)[1]
    fx0, fy0, fx1, _ = _frame(layout, 2)
    assert pos[-1, 1] < lane_1 - 5.0, "the hero did not take the exit"
    left = [i for i in range(len(pos)) if pos[i, 1] < lane_1 - 3.0]
    assert left and fx0 < pos[left[0], 0] < fx1, "the hero must leave lane 1 on screen"


# ---- merging at highway speed (Task 10b) -------------------------------------

def _merge_at_70(kit, density, seed, lanes=2, fps=30, total=16.0):
    from vidkit.motion import simulate
    from vidkit.scene import TrafficSpec
    from vidkit.timing import LineTime, Timeline
    tl = Timeline("en", [LineTime("a", 0.5, total - 1.0, Path("a.wav"))], total)
    scene = Scene("t", "driver_training", "straight_road_with_slip_road", lanes,
                  [VehicleSpec("hero", "articulated_truck", "hero", "slip_road", None)],
                  TrafficSpec(density, 70.0, seed),
                  [Beat("a", 0.0, [{"vehicle": "hero", "do": "cruise", "speed_kmh": 70},
                                   {"vehicle": "hero", "do": "merge"}], None, [], None)])
    return simulate(scene, kit, tl, fps)


def _check_merged_on_screen(kit, traj, lanes):
    layout = kit.layouts["straight_road_with_slip_road"]
    pos = traj.positions["hero"]
    lane_1 = layout.lane_paths(lanes)["lane_1"].point_at(0.0)[1]
    fx0, _, fx1, _ = _frame(layout, lanes)
    arrived = [i for i in range(len(pos)) if abs(pos[i, 1] - lane_1) < 0.05]
    assert arrived, "the truck never joined lane 1"
    assert fx0 < pos[arrived[0], 0] < fx1, "the merge must finish on screen"
    assert traj.unfinished == {}


def test_articulated_truck_merges_at_70_in_light_traffic(kit):
    _check_merged_on_screen(kit, _merge_at_70(kit, "light", 1, lanes=3), 3)


@pytest.mark.slow
@pytest.mark.parametrize("density", ["light", "medium"])
@pytest.mark.parametrize("seed", range(1, 9))
def test_merge_sweep_at_70(kit, density, seed):
    """The sweep in the Task 10b report: an articulated truck cruising at 70 km/h joins 70 km/h
    traffic on screen, for seeds 1 to 8, at the video frame rate and at the check's rate."""
    _check_merged_on_screen(kit, _merge_at_70(kit, density, seed), 2)
    assert _merge_at_70(kit, density, seed, fps=10).unfinished == {}


# ---- blind spots on the slip roads (Task 10b fix round 2) ---------------------

@pytest.mark.parametrize("name", ["straight_road_with_slip_road", "straight_road_with_exit_slip"])
def test_a_truck_on_the_extra_lane_keeps_its_blind_spot_zones(kit, name):
    """The slip layouts give a road band that covers the slip road's extra lane, so a truck
    driving in it keeps its front, rear and left zones. The band stops at the edge of the drawn
    tarmac, so the right zone (where only the 0.6 m shoulder and then verge are) stays hidden,
    the same as for a truck in lane 1: zones never spill onto the verge."""
    import math as _m

    from vidkit.articulation import HITCH_GAP, parts
    from vidkit.extras import road_band
    from vidkit.truck_aids import blind_spot_zones, on_road, place_corners
    layout = kit.layouts[name]
    aux_y = layout.lane_paths(2)["lane_1"].point_at(0.0)[1] - 3.5      # the extra lane's centre
    lo, hi = road_band(layout, 2)
    assert lo <= aux_y - 3.5 / 2 - 0.5 and hi >= layout.lane_paths(2)["lane_2"].point_at(0.0)[1] + 1.7
    cab, trailer = parts("articulated_truck", 16.5)
    x = 40.0
    poses = {"cab": (x + 16.5 / 2 - cab.length / 2, aux_y, 0.0),
             "trailer": (x + 16.5 / 2 - cab.length - HITCH_GAP - trailer.length / 2, aux_y, 0.0)}
    shown = {zone: on_road(place_corners(corners, poses), lo, hi)
             for zone, corners in blind_spot_zones("articulated_truck", 16.5)}
    for zone in ("front", "rear", "left"):
        assert shown[zone], f"{name}: the {zone} zone is hidden for a truck on the extra lane"
        assert all(lo - 1e-9 <= y <= hi + 1e-9 for _, y in shown[zone])
    assert shown["right"] == [], "only the shoulder is to the right: no red on the verge"
