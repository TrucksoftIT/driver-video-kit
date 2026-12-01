"""The Task 10b look: vehicle drawings, traffic colours, larger wrapped captions, the tinted
highlight box and the two truck teaching aids. No video is rendered here."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from vidkit.kit import load_kit
from vidkit.scene import Scene, TrafficSpec, VehicleSpec
from vidkit.style import load_style

DRIVER = Path(__file__).parent.parent / "formats" / "driver_training"
TYPES = ("car", "rigid_truck", "articulated_truck", "tanker", "danfo", "okada", "keke")
FRAME_H = 8.0


@pytest.fixture(scope="module")
def style():
    return load_style(DRIVER)


@pytest.fixture(scope="module")
def kit():
    return load_kit(DRIVER)


# ---- vehicles ----------------------------------------------------------------

def test_every_vehicle_type_draws_each_of_its_parts(kit):
    from vidkit.articulation import parts
    from vidkit.shapes import part_mobject, vehicle_width
    scale = 0.2
    for vtype in TYPES:
        length = kit.vehicle_types[vtype]
        for part in parts(vtype, length):
            mob = part_mobject(vtype, part.name, part.length, "#EE873A", scale)
            assert len(mob) >= 2, f"{vtype} {part.name} needs more than a plain box"
            assert mob.width == pytest.approx(part.length * scale, rel=0.05), vtype
            assert mob.height <= vehicle_width(vtype) * scale * 1.05 + 1e-9, vtype


def test_vehicle_types_look_different(kit):
    """Each type has its own recognisable drawing, not the same box resized."""
    from vidkit.articulation import parts
    from vidkit.shapes import part_mobject
    looks = set()
    for vtype in TYPES:
        length = kit.vehicle_types[vtype]
        sig = tuple(tuple(len(m.get_subpaths()) for m in part_mobject(vtype, p.name, p.length, "#F4F3EE", 0.2))
                    for p in parts(vtype, length))
        looks.add(sig)
    assert len(looks) == len(TYPES)


def test_shades_follow_the_fill():
    from vidkit.shapes import shade
    assert shade("#F4F3EE") < "#F4F3EE"            # light colours get a darker second tone
    assert shade("#2E3940") > "#2E3940"            # dark ones a lighter one


# ---- traffic colours -----------------------------------------------------------

def test_background_traffic_colours_vary_and_follow_the_seed(kit):
    from vidkit.traffic import place_vehicles
    layout = kit.layouts["straight_road"]
    paths = layout.lane_paths(3)

    def colours(seed):
        scene = Scene("t", "driver_training", "straight_road", 3, [], TrafficSpec("medium", 70.0, seed), [])
        return [s.colour for s in place_vehicles(scene, kit.vehicle_types, paths, 60.0)]

    a = colours(4)
    assert a == colours(4)
    assert {"traffic_1", "traffic_2", "traffic_3"} <= set(a)
    assert a.count("traffic_1") > len(a) / 4
    assert colours(5) != a


def test_colours_do_not_move_the_traffic(kit):
    from vidkit import traffic
    layout = kit.layouts["straight_road"]
    paths = layout.lane_paths(2)
    scene = Scene("t", "driver_training", "straight_road", 2, [], TrafficSpec("light", 70.0, 2), [])
    first = [(s.id, s.path, s.s) for s in traffic.place_vehicles(scene, kit.vehicle_types, paths, 30.0)]
    spawned = traffic.spawn_traffic(scene.traffic, ["lane_1", "lane_2"], 120.0,
                                    traffic.upstream_length(scene.traffic, 4.5, 30.0), 4.5, [])
    assert [i for i, _, _ in first] == [i for i, _, _ in spawned]


# ---- captions and highlight ------------------------------------------------------

def _frame_w(style, draft):
    w, h = (style.draft_width, style.draft_height) if draft else (style.width, style.height)
    return FRAME_H * w / h


def test_captions_are_larger_than_before():
    from vidkit import callouts
    assert callouts.CAPTION_SIZE >= 38   # was 30


@pytest.mark.parametrize("draft", [True, False])
def test_long_pidgin_caption_wraps_to_two_lines_and_fits(style, draft):
    from vidkit.callouts import caption_card
    from vidkit.render import CAPTION_MAX_W, CORNER_BUFF
    frame_w = _frame_w(style, draft)
    text = "Make you no ever stop for the end of slip road"   # 11 words, longer than any allowed caption
    card = caption_card(text, style, CAPTION_MAX_W * frame_w)
    assert card.lines == 2
    assert card.width <= CAPTION_MAX_W * frame_w + 1e-9
    assert card.height < FRAME_H / 4
    assert card.text_mobject.original_text.replace(" ", "") == text.replace(" ", "")
    assert card.width + 2 * CORNER_BUFF < frame_w


def test_short_caption_stays_on_one_line(style):
    from vidkit.callouts import caption_card
    from vidkit.render import CAPTION_MAX_W
    card = caption_card("Joining the main road", style, CAPTION_MAX_W * _frame_w(style, True))
    assert card.lines == 1


def test_highlight_box_has_a_light_tint_of_its_colour(style):
    from manim.utils.color import ManimColor
    from vidkit.callouts import HIGHLIGHT_TINT, highlight_box
    box = highlight_box((-1.0, -1.0, 1.0, 1.0), style)
    assert box.tint.get_fill_opacity() == pytest.approx(HIGHLIGHT_TINT)
    assert 0.05 <= HIGHLIGHT_TINT <= 0.3
    assert box.tint.get_fill_color() == ManimColor(style.colours["highlight"])


# ---- truck teaching aids ---------------------------------------------------------

def _zones(vtype="articulated_truck", length=16.5):
    from vidkit.truck_aids import blind_spot_zones
    return dict(blind_spot_zones(vtype, length))


def _world(corners, bend=0.0):
    """Corners placed for a truck pointing along +x, with the trailer turned by bend."""
    import math

    from vidkit.truck_aids import place_corners
    hitch, half = 8.25 - 3.2 - 0.4, (16.5 - 3.6) / 2      # the trailer turns about the hitch
    trailer = (hitch - half * math.cos(bend), -half * math.sin(bend), bend)
    return place_corners(corners, {"cab": (6.65, 0.0, 0.0), "trailer": trailer, "body": (0.0, 0.0, 0.0)})


def test_blind_spots_are_four_simple_even_zones():
    zones = _zones()
    assert set(zones) == {"front", "left", "right", "rear"}
    w = {k: _world(v) for k, v in zones.items()}
    assert min(x for x, _ in w["front"]) > 8.0          # ahead of the cab
    assert max(x for x, _ in w["rear"]) < -8.0          # behind the trailer
    assert min(y for _, y in w["left"]) > 0             # driver's side (left of travel)
    assert max(y for _, y in w["right"]) < 0            # passenger side
    # The right zone runs the whole length, one even lane deep: two depths only.
    depths = sorted({round(y, 6) for _, y in w["right"]})
    assert len(depths) == 2 and depths[1] - depths[0] == pytest.approx(3.5)
    xs = [x for x, _ in w["right"]]
    assert max(xs) - min(xs) == pytest.approx(16.5, abs=0.01)


def test_right_zone_is_one_piece_across_cab_and_trailer():
    zones = _zones()
    names = {part for part, _, _ in zones["right"]}
    assert names == {"cab", "trailer"}
    # Bent at the hitch, the inner edge stays connected: no corner jumps more than the hitch gap.
    pts = _world(zones["right"], bend=0.3)
    inner = [q for q, (_, _, ly) in zip(pts, zones["right"]) if ly > -2.0]
    for a, b in zip(inner, inner[1:]):
        assert abs(a[0] - b[0]) < 13.0
    gaps = [((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** 0.5 for a, b in zip(inner, inner[1:])]
    assert sorted(gaps)[0] < 0.6                          # the step across the hitch is tiny


def test_zones_scale_with_the_vehicle():
    span = lambda pts: max(x for x, _ in pts) - min(x for x, _ in pts)  # noqa: E731
    small, big = _zones("rigid_truck", 9.0), _zones()
    assert span(_world(small["rear"])) < span(_world(big["rear"]))
    assert {part for part, _, _ in small["right"]} == {"body"}


def test_zones_are_clipped_to_the_road():
    from vidkit.truck_aids import area, clip_band, on_road
    zones = _zones()
    lo, hi = -10.5, -3.5          # a two-lane road; the truck in lane 2 at y 0 would be off it
    for name, corners in zones.items():
        pts = [(x, y - 5.25) for x, y in _world(corners)]   # truck in lane 2 (centre y -5.25)
        cut = clip_band(pts, lo, hi)
        assert all(lo - 1e-9 <= y <= hi + 1e-9 for _, y in cut), name
        assert area(cut) <= area(pts) + 1e-9
    right = clip_band([(x, y - 5.25) for x, y in _world(zones["right"])], lo, hi)
    assert area(right) > 10.0     # the right zone shows over lane 1
    left = on_road([(x, y - 5.25) for x, y in _world(zones["left"])], lo, hi)
    assert left == []             # above lane 2 the zone would be on the verge: no sliver is left
    assert on_road([(x, y - 5.25) for x, y in _world(zones["right"])], lo, hi) == right


@pytest.mark.parametrize("metres", [12.0, 40.0, 87.5])
def test_stopping_bar_is_exactly_the_lesson_metres(metres):
    from vidkit.truck_aids import bar_mobject, stopping_bar
    scale = 0.2
    x0, x1 = stopping_bar(3.2, metres)
    assert x0 == pytest.approx(1.6)            # starts at the front of the cab
    assert x1 - x0 == pytest.approx(metres)
    bar = bar_mobject(3.2, metres, "#F5F2EB", "#333333", scale)
    assert bar.bar.width == pytest.approx(metres * scale)


class _FakeScene:
    """Just enough of the renderer's scene for extras.build: a plan and a clock frame."""

    def __init__(self, plan):
        self.plan, self.frame = plan, 0

    def frame_of(self):
        return self.frame


def _plan(kit, style):
    from vidkit.motion import simulate
    from vidkit.render import _Plan
    from vidkit.scene import Beat
    from vidkit.timing import LineTime, Timeline
    tl = Timeline("en", [LineTime("a", 0.5, 6.0, Path("a.wav"))], 7.0)
    scene = Scene("t", "driver_training", "straight_road", 2,
                  [VehicleSpec("hero", "articulated_truck", "hero", "left_edge", 1)], None,
                  [Beat("a", 0.0, [{"vehicle": "hero", "do": "cruise", "speed_kmh": 40}], None, [], None)])
    traj = simulate(scene, kit, tl, 10)
    return _Plan(scene, kit, style, traj, tl, "en", True, FRAME_H * 16 / 9, FRAME_H)


def test_truck_aids_move_with_the_truck(kit, style):
    from vidkit.extras import build, road_band
    plan = _plan(kit, style)
    fake = _FakeScene(plan)
    bar = build(fake, {"type": "stopping_distance", "on": "hero", "metres": 30,
                       "label": {"en": "30 m", "pcm": "30 m"}}, 0)
    zones = build(fake, {"type": "blind_spots", "on": "hero", "label": {"en": "Blind spots", "pcm": "Blind spots"}}, 0)
    (cab, cab_pose), _ = plan.part_poses("hero")
    for f in (0, 40):
        fake.frame = f
        bar.update()
        zones.update()
        x, y, _ = cab_pose[f]
        front = np.array(plan.view.to_frame(x + cab.length / 2, y))
        assert bar[0].bar.get_left()[0] == pytest.approx(front[0], abs=1e-6)
        assert bar[0].bar.width == pytest.approx(30 * plan.view.scale)
        assert zones[0].get_center()[0] > plan.view.to_frame(x - 30.0, y)[0]
        lo, hi = road_band(plan.layout, 2)
        ys = zones[0].get_all_points()[:, 1]
        assert ys.min() >= plan.view.to_frame(0, lo)[1] - 1e-6
        assert ys.max() <= plan.view.to_frame(0, hi)[1] + 1e-6
    assert len(zones) == 2   # the zones (one path) and the label


def test_truck_aids_refuse_a_missing_vehicle_or_bad_metres(kit, style):
    from vidkit.errors import VidkitError
    from vidkit.extras import build
    fake = _FakeScene(_plan(kit, style))
    with pytest.raises(VidkitError, match="needs 'on'"):
        build(fake, {"type": "blind_spots"}, 0)
    with pytest.raises(VidkitError, match="above 0"):
        build(fake, {"type": "stopping_distance", "on": "hero", "metres": -3}, 0)


def test_vehicle_drawings_are_made_once_and_copied(monkeypatch):
    from vidkit import shapes
    shapes._MADE.clear()
    calls = []
    real = shapes._draw_part
    monkeypatch.setattr(shapes, "_draw_part", lambda *a: calls.append(a) or real(*a))
    a = shapes.part_mobject("car", "body", 4.5, "#F4F3EE", 0.2)
    b = shapes.part_mobject("car", "body", 4.5, "#F4F3EE", 0.2)
    c = shapes.part_mobject("car", "body", 4.5, "#2E3940", 0.2)
    assert len(calls) == 2 and a is not b
    a.shift((1.0, 0.0, 0.0))
    assert b.get_center()[0] == pytest.approx(0.0, abs=1e-9)   # copies move on their own
    assert c[0].get_fill_color() != a[0].get_fill_color()
