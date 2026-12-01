from __future__ import annotations

import copy
from pathlib import Path

import pytest
import yaml

from vidkit import cli
from vidkit.checker import Problem, check_scene
from vidkit.errors import VidkitError
from vidkit.kit import load_kit
from vidkit.scene import load_scene
from vidkit.script import load_script
from vidkit.style import load_style

FIX = Path(__file__).parent / "fixtures"
LESSON = FIX / "lesson_ok"
FORMAT = FIX / "test_format"


@pytest.fixture
def base():
    return yaml.safe_load((LESSON / "scene.yaml").read_text(encoding="utf-8"))


def run(data, tmp_path):
    p = tmp_path / "scene.yaml"
    p.write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")
    scene = load_scene(p)
    return check_scene(scene, load_script(LESSON / "script.md"), load_style(FORMAT), load_kit(FORMAT))


def has(problems, where, phrase):
    return any(p.where == where and phrase in p.message for p in problems)


def test_ok_scene_has_no_problems(base, tmp_path):
    assert run(base, tmp_path) == []


def test_load_scene_fields():
    s = load_scene(LESSON / "scene.yaml")
    assert s.layout == "straight" and s.lanes == 3
    assert s.traffic.density == "medium" and s.traffic.seed == 7
    assert [v.id for v in s.vehicles] == ["hero"]
    assert s.vehicles[0].colour == "traffic_1"
    assert s.beats[0].tags[0]["on"] == "hero"
    assert s.beats[1].extras[0]["type"] == "arrow"
    assert s.beats[1].at == 0.0


def test_unknown_layout(base, tmp_path):
    base["layout"] = "roundabout"
    assert has(run(base, tmp_path), "scene", "layout")


def test_unknown_vehicle_type(base, tmp_path):
    base["vehicles"][0]["type"] = "tank"
    assert has(run(base, tmp_path), "vehicle hero", "tank")


def test_unknown_action(base, tmp_path):
    base["beats"][0]["actions"][0]["do"] = "fly"
    assert has(run(base, tmp_path), "beat 1 (hook)", "fly")


def test_unknown_highlight(base, tmp_path):
    base["beats"][0]["highlight"] = "nowhere"
    assert has(run(base, tmp_path), "beat 1 (hook)", "nowhere")


def test_unknown_extra(base, tmp_path):
    kit = load_kit(FORMAT)
    kit.extras = kit.extras - {"arrow"}
    p = tmp_path / "scene.yaml"
    p.write_text(yaml.safe_dump(base), encoding="utf-8")
    problems = check_scene(load_scene(p), load_script(LESSON / "script.md"), load_style(FORMAT), kit)
    assert has(problems, "beat 2 (merge)", "arrow")


def test_unknown_beat_key_is_load_error(base, tmp_path):
    base["beats"][0]["captoin"] = {"en": "a", "pcm": "b"}
    p = tmp_path / "s.yaml"
    p.write_text(yaml.safe_dump(base), encoding="utf-8")
    with pytest.raises(VidkitError, match="captoin"):
        load_scene(p)


def test_two_traffic_items_is_load_error(base, tmp_path):
    base["vehicles"].append({"traffic": "light", "speed_kmh": 50, "seed": 1})
    p = tmp_path / "s.yaml"
    p.write_text(yaml.safe_dump(base), encoding="utf-8")
    with pytest.raises(VidkitError, match="traffic"):
        load_scene(p)


def test_no_hero(base, tmp_path):
    base["vehicles"][0]["id"] = "other"
    base["beats"][0]["actions"][0]["vehicle"] = "other"
    base["beats"][0]["tag"]["on"] = "other"
    assert has(run(base, tmp_path), "scene", "hero")


def test_two_heroes(base, tmp_path):
    base["vehicles"].append({"id": "hero", "type": "car", "start": "left_edge"})
    assert has(run(base, tmp_path), "scene", "hero")


def test_bad_start(base, tmp_path):
    base["vehicles"][0]["start"] = "moon"
    assert has(run(base, tmp_path), "vehicle hero", "moon")


def test_bad_lanes(base, tmp_path):
    base["lanes"] = 9
    assert has(run(base, tmp_path), "scene", "lanes")


def test_line_not_in_script(base, tmp_path):
    base["beats"][1]["line"] = "ghost"
    assert has(run(base, tmp_path), "beat 2 (ghost)", "script")


def test_caption_missing_pcm(base, tmp_path):
    del base["beats"][0]["caption"]["pcm"]
    assert has(run(base, tmp_path), "beat 1 (hook)", "pcm")


def test_tag_missing_en(base, tmp_path):
    del base["beats"][0]["tag"]["text"]["en"]
    assert has(run(base, tmp_path), "beat 1 (hook)", "en")


def test_extra_label_missing_pcm(base, tmp_path):
    del base["beats"][1]["arrow"]["label"]["pcm"]
    assert has(run(base, tmp_path), "beat 2 (merge)", "pcm")


@pytest.mark.parametrize("lang,n,ok", [("en", 7, True), ("en", 8, False), ("pcm", 9, True), ("pcm", 10, False)])
def test_caption_word_limits(base, tmp_path, lang, n, ok):
    base["beats"][0]["caption"][lang] = " ".join(["w"] * n)
    problems = run(base, tmp_path)
    assert (not has(problems, "beat 1 (hook)", "words")) == ok


def test_tag_word_limit(base, tmp_path):
    base["beats"][0]["tag"]["text"]["en"] = "one two three four"
    assert has(run(base, tmp_path), "beat 1 (hook)", "words")
    base["beats"][0]["tag"]["text"]["en"] = "one two three"
    assert not has(run(base, tmp_path), "beat 1 (hook)", "words")


def test_three_tags_in_one_beat(base, tmp_path):
    t = {"on": "hero", "text": {"en": "a", "pcm": "b"}}
    base["beats"][0]["tags"] = [t, t, t]
    del base["beats"][0]["tag"]
    assert has(run(base, tmp_path), "beat 1 (hook)", "tags")


def test_unknown_colour_and_vehicle_ids(base, tmp_path):
    base["vehicles"][0]["colour"] = "pink"
    base["beats"][0]["actions"][0]["vehicle"] = "ghost"
    problems = run(base, tmp_path)
    assert has(problems, "vehicle hero", "pink")
    assert has(problems, "beat 1 (hook)", "ghost")


def test_cli_check(capsys):
    assert cli.main(["check", str(LESSON), "--format", str(FORMAT)]) == 0


def test_cli_check_fails(tmp_path, base, capsys):
    base["layout"] = "nope"
    (tmp_path / "scene.yaml").write_text(yaml.safe_dump(base), encoding="utf-8")
    (tmp_path / "script.md").write_text((LESSON / "script.md").read_text(encoding="utf-8"), encoding="utf-8")
    assert cli.main(["check", str(tmp_path), "--format", str(FORMAT)]) == 1
    assert "scene: " in capsys.readouterr().out


# ---- fix round 1 ----

def _write(tmp_path, data):
    p = tmp_path / "s.yaml"
    p.write_text(yaml.safe_dump(data), encoding="utf-8")
    return p


def test_package_kit_with_relative_import_and_dataclass(tmp_path):
    kit_dir = tmp_path / "my format" / "kit"
    kit_dir.mkdir(parents=True)
    (kit_dir / "roads.py").write_text(
        "from __future__ import annotations\n"
        "from dataclasses import dataclass\n"
        "@dataclass\nclass R:\n    n: int\n", encoding="utf-8")
    (kit_dir / "__init__.py").write_text(
        "from types import SimpleNamespace\nfrom .roads import R\n"
        "KIT = SimpleNamespace(layouts={}, vehicle_types={}, actions=set(), extras=set(), r=R(3))\n",
        encoding="utf-8")
    assert load_kit(tmp_path / "my format").r.n == 3


def test_no_kit_found(tmp_path):
    with pytest.raises(VidkitError, match="No kit found"):
        load_kit(tmp_path)


def test_kit_without_KIT(tmp_path):
    (tmp_path / "kit.py").write_text("X = 1\n", encoding="utf-8")
    with pytest.raises(VidkitError, match="KIT"):
        load_kit(tmp_path)


def test_bad_lanes_value_is_load_error(base, tmp_path):
    base["lanes"] = "three"
    with pytest.raises(VidkitError, match="lanes"):
        load_scene(_write(tmp_path, base))


def test_bad_at_value_names_beat(base, tmp_path):
    base["beats"][1]["at"] = "soon"
    with pytest.raises(VidkitError, match=r"beat 2 \(merge\).*at"):
        load_scene(_write(tmp_path, base))


def test_bad_traffic_values(base, tmp_path):
    base["vehicles"][1]["seed"] = "x"
    with pytest.raises(VidkitError, match="seed"):
        load_scene(_write(tmp_path, base))


def test_duplicate_vehicle_ids(base, tmp_path):
    base["vehicles"].append({"id": "hero", "type": "car", "start": "left_edge"})
    base["vehicles"].append({"id": "c1", "type": "car", "start": "left_edge"})
    base["vehicles"].append({"id": "c1", "type": "car", "start": "left_edge"})
    problems = run(base, tmp_path)
    assert has(problems, "vehicle c1", "share the id")
    assert has(problems, "vehicle hero", "share the id")


def test_extras_unquoted_on_key_is_read_as_on(tmp_path):
    text = (LESSON / "scene.yaml").read_text(encoding="utf-8").replace(
        "    arrow:\n", "    tick:\n      on: hero\n    arrow:\n")
    p = tmp_path / "scene.yaml"
    p.write_text(text, encoding="utf-8")
    tick = next(e for e in load_scene(p).beats[1].extras if e["type"] == "tick")
    assert tick["on"] == "hero" and True not in tick


def test_extras_must_name_vehicles_in_the_scene(base, tmp_path):
    base["beats"][1]["tick"] = {"on": "ghost"}
    base["beats"][1]["gap_bracket"] = {"a": "nobody", "b": "phantom",
                                       "label": {"en": "2 s", "pcm": "2 s"}}
    problems = run(base, tmp_path)
    for vid in ("ghost", "nobody", "phantom"):
        assert has(problems, "beat 2 (merge)", f"'{vid}'"), vid


def test_extras_with_known_vehicles_pass(base, tmp_path):
    base["beats"][1]["tick"] = {"on": "hero"}
    base["beats"][1]["gap_bracket"] = {"a": "hero", "b": "hero", "label": {"en": "2 s", "pcm": "2 s"}}
    assert run(base, tmp_path) == []


# ---- truck teaching aids (Task 10b) ----

def _aid(base, tmp_path, **extra):
    base["beats"][0].update(extra)
    return run(base, tmp_path)


def test_truck_aids_are_read_as_extras(base, tmp_path):
    base["beats"][0]["blind_spots"] = {"on": "hero", "label": {"en": "Blind spots", "pcm": "Blind spots"}}
    base["beats"][0]["stopping_distance"] = {"on": "hero", "metres": 40, "label": {"en": "40 m", "pcm": "40 m"}}
    p = tmp_path / "scene.yaml"
    p.write_text(yaml.safe_dump(base), encoding="utf-8")
    extras = load_scene(p).beats[0].extras
    assert [e["type"] for e in extras] == ["blind_spots", "stopping_distance"]
    assert run(base, tmp_path) == []


def test_truck_aids_need_a_vehicle(base, tmp_path):
    problems = _aid(base, tmp_path, blind_spots={"label": {"en": "a", "pcm": "a"}},
                    stopping_distance={"metres": 30, "label": {"en": "a", "pcm": "a"}})
    assert has(problems, "beat 1 (hook)", "The blind_spots needs 'on'")
    assert has(problems, "beat 1 (hook)", "The stopping_distance needs 'on'")


def test_truck_aids_on_an_unknown_vehicle(base, tmp_path):
    problems = _aid(base, tmp_path, blind_spots={"on": "lorry"})
    assert has(problems, "beat 1 (hook)", "'lorry', which is not in the scene")


@pytest.mark.parametrize("metres", [0, -5, "far", True, None, float("nan")])
def test_stopping_distance_needs_positive_metres(base, tmp_path, metres):
    problems = _aid(base, tmp_path, stopping_distance={"on": "hero", "metres": metres,
                                                       "label": {"en": "a", "pcm": "a"}})
    assert has(problems, "beat 1 (hook)", "'metres' must be a number above 0")


def test_stopping_distance_needs_metres_and_a_label(base, tmp_path):
    problems = _aid(base, tmp_path, stopping_distance={"on": "hero"})
    assert has(problems, "beat 1 (hook)", "needs 'metres'")
    assert has(problems, "beat 1 (hook)", "needs a label")
    problems = _aid(base, tmp_path, stopping_distance={"on": "hero", "metres": 12.5,
                                                       "label": {"en": "12.5 m"}})
    assert has(problems, "beat 1 (hook)", "missing pcm")


# ---- movement check (vidkit check simulates the scene) ----

SLIP = {"layout": "straight_with_slip", "lanes": 3}


def _slip_scene(base, traffic, merge_line="hook"):
    base.update(SLIP)
    base["vehicles"] = [{"id": "hero", "type": "car", "colour": "hero", "start": "slip_road"}]
    if traffic is not None:
        base["vehicles"].append(traffic)
    for beat in base["beats"]:
        beat.pop("highlight", None)
        beat.pop("arrow", None)
        beat["actions"] = []
    base["beats"][[b["line"] for b in base["beats"]].index(merge_line)]["actions"] = [{"vehicle": "hero", "do": "merge"}]
    return base


def _motion(base, tmp_path):
    from vidkit.simcheck import check_motion
    p = tmp_path / "scene.yaml"
    p.write_text(yaml.safe_dump(base), encoding="utf-8")
    scene, script = load_scene(p), load_script(LESSON / "script.md")
    style, kit = load_style(FORMAT), load_kit(FORMAT)
    assert check_scene(scene, script, style, kit) == []
    return check_motion(scene, script, style, kit)


def test_movement_check_warns_when_a_merge_cannot_finish(base, tmp_path):
    """The lesson is about 6 s long: far too short for a car to reach the merge zone 120 m away."""
    problems = _motion(_slip_scene(base, None), tmp_path)
    assert problems == [Problem("vehicle hero", "Never finished merging with the estimated English and "
                                                "Pidgin timing. Give the merge earlier in the script, "
                                                "slow the traffic, or allow more time.")]


def test_movement_check_is_quiet_when_the_merge_finishes(base, tmp_path, monkeypatch):
    from vidkit import simcheck
    monkeypatch.setattr(simcheck, "MIN_LINE_S", 9.0)   # each line at least 9 s: time to reach the zone
    assert _motion(_slip_scene(base, None), tmp_path) == []


def test_movement_check_names_lane_changes_and_exits(base, tmp_path):
    base["beats"][1]["actions"] = [{"vehicle": "hero", "do": "change_lane", "to": 3}]
    base["beats"][1]["at"] = 3.0
    problems = _motion(base, tmp_path)
    assert problems and "Never finished changing lane" in problems[0].message
    assert "Give the lane change earlier" in problems[0].message


def test_cli_check_runs_the_movement_check(tmp_path, base, capsys):
    (tmp_path / "scene.yaml").write_text(yaml.safe_dump(_slip_scene(base, None)), encoding="utf-8")
    (tmp_path / "script.md").write_text((LESSON / "script.md").read_text(encoding="utf-8"), encoding="utf-8")
    assert cli.main(["check", str(tmp_path), "--format", str(FORMAT)]) == 0   # warnings do not fail the check
    out = capsys.readouterr().out
    assert "Warning: vehicle hero: Never finished merging" in out


def test_movement_check_names_the_language_that_runs_short(base, tmp_path, monkeypatch):
    """Only the Pidgin timing is too short: the warning says so."""
    from vidkit import simcheck
    real = simcheck.estimate_timeline
    monkeypatch.setattr(simcheck, "MIN_LINE_S", 9.0)
    monkeypatch.setattr(simcheck, "estimate_timeline",
                        lambda script, style, lang="en": real(script, style, lang) if lang == "en" else
                        _short(real(script, style, lang)))
    problems = _motion(_slip_scene(base, None), tmp_path)
    assert len(problems) == 1 and "estimated Pidgin timing" in problems[0].message


def _short(timeline):
    from vidkit.timing import LineTime, Timeline
    lines = [LineTime(l.id, 0.5 + k * 1.0, 1.2 + k * 1.0, l.wav) for k, l in enumerate(timeline.lines)]
    return Timeline(timeline.lang, lines, lines[-1].end + 1.0)


def test_report_lists_warnings(tmp_path):
    from vidkit.report import write_report
    path = write_report(tmp_path / "check-report.md", "x", [], [],
                        [Problem("vehicle hero", "Never finished merging.")])
    text = path.read_text(encoding="utf-8")
    assert "## Warnings" in text and "- Warning: vehicle hero: Never finished merging." in text


def test_movement_check_is_quick_for_a_two_minute_lesson(tmp_path):
    """A 2-minute lesson with medium traffic on the driver format checks well under 5 s."""
    import time

    from vidkit.simcheck import check_motion
    from vidkit.scene import Beat, Scene, TrafficSpec, VehicleSpec
    from vidkit.script import Line, Script
    drv = Path(__file__).parent.parent / "formats" / "driver_training"
    words = " ".join(["word"] * 23)    # 10 s a line
    script = Script("long", "Long", None, [Line(f"l{k}", words, words, "x") for k in range(12)])
    scene = Scene("t", "driver_training", "straight_road_with_slip_road", 3,
                  [VehicleSpec("hero", "articulated_truck", "hero", "slip_road", None)],
                  TrafficSpec("medium", 70.0, 3),
                  [Beat("l0", 0.0, [{"vehicle": "hero", "do": "merge"}], None, [], None)])
    start = time.perf_counter()
    problems = check_motion(scene, script, load_style(drv), load_kit(drv))
    took = time.perf_counter() - start
    assert problems == []
    assert took < 5.0, f"took {took:.1f} s"
