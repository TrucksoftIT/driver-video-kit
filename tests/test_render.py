import dataclasses
import json
import shutil
import subprocess
from pathlib import Path

import pytest

from vidkit.errors import VidkitError
from vidkit.style import load_style

FIXTURES = Path(__file__).parent / "fixtures"
SPECIAL = "Pay ₦500 & don't <stop>"


# ---- helpers ----------------------------------------------------------------

@pytest.fixture(autouse=True)
def manim_media(tmp_path):
    """Keep Manim's text files out of the repo: they go to a temp folder."""
    from manim import tempconfig
    with tempconfig({"media_dir": str(tmp_path / "manim-media")}):
        yield


def make_format(root: Path) -> Path:
    """Copy the test format to root/format with the fake voice and a 1 second minimum length."""
    fmt = root / "format"
    shutil.copytree(FIXTURES / "test_format", fmt, ignore=shutil.ignore_patterns("__pycache__"))
    toml = fmt / "style.toml"
    text = toml.read_text(encoding="utf-8")
    text = text.replace('engine = "silent"', 'engine = "fake"').replace("min = 60", "min = 1")
    toml.write_text(text, encoding="utf-8")
    return fmt


def make_lesson(root: Path, name: str = "lesson_short") -> Path:
    dst = root / name
    shutil.copytree(FIXTURES / "lesson_short", dst)
    return dst


def probe(video: Path) -> dict:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(video)],
        capture_output=True, text=True, check=True)
    return json.loads(out.stdout)


# ---- fast tests (no video rendering) ------------------------------------------

def test_caption_card_keeps_special_characters(test_format_dir):
    from vidkit.callouts import caption_card
    card = caption_card(SPECIAL, load_style(test_format_dir))
    assert card.text_mobject.original_text == SPECIAL
    assert card.width > 0 and card.height > 0


def test_text_uses_the_format_font(test_format_dir):
    from manim import NORMAL, Text
    from vidkit.callouts import label
    style = load_style(test_format_dir)
    ours = label("Rag 123 WWW iii", style, weight=NORMAL)
    fallback = Text("Rag 123 WWW iii", font="NoSuchFontXyz", weight=NORMAL, font_size=22,
                    warn_missing_font=False, use_svg_cache=False)
    assert ours.width != pytest.approx(fallback.width, rel=1e-3)


@pytest.mark.slow
def test_text_stays_quick_after_the_first(test_format_dir):
    import time

    from vidkit.callouts import label
    style = load_style(test_format_dir)
    label("warm up", style)
    start = time.perf_counter()
    label("Rag 123 WWW iii", style)
    assert time.perf_counter() - start < 5.0


def test_font_the_text_engine_cannot_find_is_refused(test_format_dir, monkeypatch, tmp_path):
    from vidkit import callouts
    monkeypatch.setenv("VIDKIT_CACHE_DIR", str(tmp_path))   # nothing remembered: the check runs
    monkeypatch.setattr(callouts, "_sample_svg", lambda family: b"<svg/>")  # same as the fallback
    callouts._register.cache_clear()
    try:
        with pytest.raises(VidkitError, match="Inter-Regular.ttf"):
            callouts.font_family(load_style(test_format_dir))
    finally:
        callouts._register.cache_clear()


def test_font_check_is_remembered_between_runs(test_format_dir, tmp_path, monkeypatch):
    """A font file that passed the fallback check is remembered (path, time and size), so the
    next run (a fresh process: here a cleared in-memory cache) skips the check."""
    from vidkit import callouts
    monkeypatch.setenv("VIDKIT_CACHE_DIR", str(tmp_path))
    path = str((test_format_dir / "fonts" / "Inter-Regular.ttf").resolve())
    real = callouts._sample_svg
    asked: list[str] = []
    monkeypatch.setattr(callouts, "_sample_svg", lambda family: asked.append(family) or real(family))
    callouts._register.cache_clear()
    try:
        family = callouts._register(path)
        assert callouts.FALLBACK in asked and (tmp_path / "font-check.json").is_file()
        asked.clear()
        callouts._register.cache_clear()
        assert callouts._register(path) == family
        assert asked == [family]          # only the warm-up draw; no fallback check this time
    finally:
        callouts._register.cache_clear()


def test_all_callouts_build(test_format_dir):
    from vidkit import callouts as c
    style = load_style(test_format_dir)
    for mob in (c.pointer_tag("You & me", (1.0, 0.0), style),
                c.highlight_box((-1.0, -1.0, 1.0, 1.0), style),
                c.arrow((0.0, 0.0), (2.0, 0.5), style),
                c.gap_bracket((0.0, 0.0), (3.0, 0.0), "2 s <gap>", style),
                c.speed_tag(80, (0.0, 0.0), style),
                c.tick((0.0, 0.0), style),
                c.cross((0.0, 0.0), style)):
        assert mob.width > 0


def test_missing_font_names_the_path(test_format_dir, tmp_path):
    from vidkit.callouts import caption_card
    style = dataclasses.replace(load_style(test_format_dir), font_path=tmp_path / "nope" / "Gone.ttf")
    with pytest.raises(VidkitError, match="Gone.ttf"):
        caption_card("Hello", style)


def test_vehicles_in_view_per_frame_range():
    import numpy as np
    from vidkit.motion import Trajectories
    from vidkit.view import View, vehicles_in_view
    frames = 300
    leaving = np.zeros((frames, 3))
    leaving[:, 0] = np.linspace(40.0, 2000.0, frames)   # drives out of view early
    parked = np.zeros((frames, 3))
    parked[:, 0] = 60.0
    upstream = np.zeros((frames, 3))
    upstream[:, 0] = np.linspace(-3000.0, -2000.0, frames)  # never in view
    traj = Trajectories(30, {"a": leaving, "b": parked, "c": upstream})
    view = View(cx=55.0, cy=0.0, scale=16.0 / 120.0)
    assert vehicles_in_view(traj, view, 16.0, 9.0, 0, 30) == ["a", "b"]
    assert vehicles_in_view(traj, view, 16.0, 9.0, 200, 260) == ["b"]


def test_frame_chunks_split_long_segments():
    from vidkit.view import chunks
    assert chunks(0, 150, 60) == [(0, 60), (60, 120), (120, 150)]
    assert chunks(10, 10, 60) == []
    assert chunks(5, 30, 60) == [(5, 30)]


def test_camera_uses_layout_view(test_format_dir):
    from vidkit.kit import load_kit
    from vidkit.view import make_view
    layout = load_kit(test_format_dir).layouts["straight"]
    cx, cy, width_m = layout.view(2)
    view = make_view(layout, 2, 16.0, 9.0)
    assert view.scale == pytest.approx(16.0 / width_m)
    assert view.to_frame(cx, cy) == pytest.approx((0.0, 0.0, 0.0))


def test_camera_fits_lane_paths_and_keeps_aspect(test_format_dir):
    from vidkit.kit import load_kit
    from vidkit.view import make_view
    layout = load_kit(test_format_dir).layouts["straight_with_slip"]
    assert not hasattr(layout, "view")
    view = make_view(layout, 2, 16.0, 9.0)
    xs, ys = [], []
    for p in layout.lane_paths(2).values():
        for x, y in p.points:
            fx, fy, _ = view.to_frame(x, y)
            xs.append(fx)
            ys.append(fy)
    assert -8.0 < min(xs) < max(xs) < 8.0 and -4.5 < min(ys) < max(ys) < 4.5
    # One scale for both axes, so the road keeps its shape.
    a, b = view.to_frame(0.0, 0.0), view.to_frame(10.0, 10.0)
    assert b[0] - a[0] == pytest.approx(b[1] - a[1])


def test_kit_draw_returns_a_mobject(test_format_dir):
    from manim import Mobject
    from vidkit.kit import load_kit
    style = load_style(test_format_dir)
    for layout in load_kit(test_format_dir).layouts.values():
        assert isinstance(layout.draw(style, 3), Mobject)


def _voice_files(tmp_path: Path, n: int = 2) -> list[Path]:
    wavs = []
    for i in range(n):
        w = tmp_path / "with space" / f"l{i}.wav"
        w.parent.mkdir(parents=True, exist_ok=True)
        w.write_bytes(b"")
        wavs.append(w)
    return wavs


def _timeline(wavs):
    from vidkit.timing import build_timeline
    ids = [f"l{i}" for i in range(len(wavs))]
    return build_timeline("en", ids, dict(zip(ids, wavs)), {i: 1.5 for i in ids}, 0.3)


def test_voice_track_args_concat_lines_with_silences_and_loudnorm(tmp_path):
    from vidkit.mux import build_voice_args
    wavs = _voice_files(tmp_path)
    args = build_voice_args(_timeline(wavs), tmp_path / "voice.wav")
    assert isinstance(args, list) and all(isinstance(a, str) for a in args)
    assert args[0] == "ffmpeg"
    for w in wavs:
        assert str(w) in args  # a path with a space stays one argument
    graph = args[args.index("-filter_complex") + 1]
    assert "loudnorm=I=-16" in graph and "concat=n=" in graph


def test_mux_args_have_two_audio_inputs_with_music(tmp_path, test_format_dir):
    from vidkit.mux import build_mux_args
    style = dataclasses.replace(load_style(test_format_dir), music_path=tmp_path / "music.mp3",
                                music_volume_db=-20.0)
    tl = _timeline(_voice_files(tmp_path))
    args = build_mux_args(tmp_path / "v.mp4", tmp_path / "voice.wav", tl, style, tmp_path / "out.mp4")
    inputs = [args[i + 1] for i, a in enumerate(args) if a == "-i"]
    assert inputs == [str(tmp_path / "v.mp4"), str(tmp_path / "voice.wav"), str(tmp_path / "music.mp3")]
    graph = args[args.index("-filter_complex") + 1]
    assert "volume=-20" in graph and "amix" in graph
    assert "libx264" in args and "aac" in args


def test_mux_args_without_music_have_one_audio_input(tmp_path, test_format_dir):
    from vidkit.mux import build_mux_args
    style = load_style(test_format_dir)
    tl = _timeline(_voice_files(tmp_path))
    args = build_mux_args(tmp_path / "v.mp4", tmp_path / "voice.wav", tl, style, tmp_path / "out.mp4")
    assert args.count("-i") == 2
    assert args[args.index("-t") + 1] == f"{tl.total:.3f}"


def test_report_says_no_problems(tmp_path):
    from vidkit.report import write_report
    path = write_report(tmp_path / "check-report.md", "my-lesson", [], [])
    assert "No problems found." in path.read_text(encoding="utf-8")


def test_final_pcm_needs_approval_and_writes_no_video(tmp_path, fake_engine):
    from vidkit.pipeline import render_lesson
    root = tmp_path / "with space"
    fmt, lesson = make_format(root), make_lesson(root)
    with pytest.raises(VidkitError, match="Pidgin speaker"):
        render_lesson(lesson, fmt, ["pcm"], draft=False, out_root=root / "videos")
    out = root / "videos" / "lesson-short"
    assert not (out / "pcm.mp4").exists()
    assert "pcm" in (out / "check-report.md").read_text(encoding="utf-8")
    assert fake_engine.calls == []


def test_failing_checker_writes_report_and_renders_nothing(tmp_path, fake_engine):
    from vidkit.pipeline import render_lesson
    root = tmp_path / "with space"
    fmt, lesson = make_format(root), make_lesson(root)
    scene = lesson / "scene.yaml"
    scene.write_text(scene.read_text(encoding="utf-8").replace("layout: straight", "layout: nowhere"),
                     encoding="utf-8")
    with pytest.raises(VidkitError, match="check-report.md"):
        render_lesson(lesson, fmt, ["en"], draft=True, out_root=root / "videos")
    out = root / "videos" / "lesson-short"
    report = (out / "check-report.md").read_text(encoding="utf-8")
    assert "nowhere" in report
    assert list(out.glob("*.mp4")) == [] and fake_engine.calls == []


def test_an_unexpected_error_in_one_language_does_not_stop_the_other(tmp_path, fake_engine, monkeypatch):
    from vidkit import render
    from vidkit.pipeline import render_lesson
    root = tmp_path / "with space"
    fmt, lesson = make_format(root), make_lesson(root)
    calls = []

    def fake_render(**kw):
        calls.append(kw["lang"])
        if kw["lang"] == "en":
            raise RuntimeError("boom in the kit")
        raise VidkitError("pcm reached the renderer")
    monkeypatch.setattr(render, "render_silent", fake_render)
    with pytest.raises(VidkitError, match="en, pcm"):
        render_lesson(lesson, fmt, ["en", "pcm"], draft=True, out_root=root / "videos")
    assert calls == ["en", "pcm"]
    report = (root / "videos" / "lesson-short" / "check-report.md").read_text(encoding="utf-8")
    assert "RuntimeError: boom in the kit" in report and "No problems found." not in report


def test_unknown_language_is_refused(tmp_path, fake_engine):
    from vidkit.pipeline import render_lesson
    root = tmp_path / "with space"
    fmt, lesson = make_format(root), make_lesson(root)
    with pytest.raises(VidkitError, match="yo"):
        render_lesson(lesson, fmt, ["yo"], draft=True, out_root=root / "videos")


# ---- slow tests (real renders) ----------------------------------------------

@pytest.mark.slow
def test_draft_en_render_under_a_path_with_spaces(tmp_path, fake_engine):
    from vidkit.pipeline import render_lesson
    from vidkit.script import load_script
    from vidkit.voice import voice_lesson
    root = tmp_path / "with space"
    fmt, lesson = make_format(root), make_lesson(root)
    assert SPECIAL in (lesson / "scene.yaml").read_text(encoding="utf-8")  # Review Focus 1
    out_root = root / "videos"

    written = render_lesson(lesson, fmt, ["en"], draft=True, out_root=out_root)

    out = out_root / "lesson-short"
    video = out / "en.draft.mp4"
    assert written == [video]
    info = probe(video)
    v = next(s for s in info["streams"] if s["codec_type"] == "video")
    assert (v["width"], v["height"]) == (1280, 720)
    assert v["codec_name"] == "h264"
    num, den = v["r_frame_rate"].split("/")
    assert int(num) / int(den) == pytest.approx(30.0)
    assert any(s["codec_type"] == "audio" and s["codec_name"] == "aac" for s in info["streams"])
    total = voice_lesson(lesson, load_script(lesson / "script.md"), load_style(fmt), "en").total
    assert float(info["format"]["duration"]) == pytest.approx(total, abs=0.2)
    for name in ("en.srt", "frames.png", "scene.yaml", "script.md"):
        assert (out / name).is_file(), name
    assert "No problems found." in (out / "check-report.md").read_text(encoding="utf-8")
    assert not (out / "en.mp4").exists()
    assert [p.name for p in out.iterdir() if p.is_dir()] == []  # Manim temp media cleaned up


@pytest.mark.slow
def test_long_pcm_fails_length_but_en_still_renders(tmp_path, fake_engine):
    from vidkit.pipeline import render_lesson
    root = tmp_path / "with space"
    fmt, lesson = make_format(root), make_lesson(root)
    script = lesson / "script.md"
    long_pcm = "pcm: " + "Make you no stop for there. " * 90  # about 2500 characters, over 120 s
    script.write_text(script.read_text(encoding="utf-8").replace(
        "pcm: Match their speed, then enter one gap.", long_pcm.strip()), encoding="utf-8")

    with pytest.raises(VidkitError, match="pcm"):
        render_lesson(lesson, fmt, ["en", "pcm"], draft=True, out_root=root / "videos")

    out = root / "videos" / "lesson-short"
    assert (out / "en.draft.mp4").is_file()
    assert not (out / "pcm.draft.mp4").exists()
    report = (out / "check-report.md").read_text(encoding="utf-8")
    assert "pcm" in report and "too long" in report


@pytest.mark.slow
def test_contact_sheet_and_frames_command(tmp_path):
    from vidkit.cli import main
    from vidkit.frames import contact_sheet
    from PIL import Image
    video = tmp_path / "with space" / "clip.mp4"
    video.parent.mkdir()
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i",
                    "testsrc=size=320x180:rate=30:duration=7", "-pix_fmt", "yuv420p", str(video)], check=True)
    sheet = contact_sheet(video, tmp_path / "with space" / "sheet.png", every_s=2.0)
    with Image.open(sheet) as im:
        assert im.width > 320 and im.height >= 90
    assert main(["frames", str(video), "--every", "3"]) == 0
    assert (video.parent / "clip.frames.png").is_file()
