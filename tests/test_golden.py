import shutil
from pathlib import Path

import pytest

from vidkit.errors import VidkitError

FIXTURE_FORMAT = Path(__file__).parent / "fixtures" / "test_format"
FRAMES = ("frame_25.png", "frame_50.png", "frame_75.png")


@pytest.fixture(autouse=True)
def manim_media(tmp_path):
    from manim import tempconfig
    with tempconfig({"media_dir": str(tmp_path / "manim-media")}):
        yield


def copy_format(tmp_path: Path) -> Path:
    fmt = tmp_path / "format"
    shutil.copytree(FIXTURE_FORMAT, fmt, ignore=shutil.ignore_patterns("__pycache__"))
    return fmt


def test_check_without_golden_frames_says_so(tmp_path):
    from vidkit.golden import golden_check
    problems = golden_check(copy_format(tmp_path))
    assert problems and "golden" in problems[0].message.lower()


def test_save_without_a_sample_is_a_plain_error(tmp_path):
    from vidkit.golden import golden_save
    fmt = copy_format(tmp_path)
    shutil.rmtree(fmt / "examples")
    with pytest.raises(VidkitError, match="sample"):
        golden_save(fmt)


@pytest.mark.slow
def test_unchanged_render_passes(tmp_path):
    from vidkit.golden import golden_check, golden_save
    fmt = copy_format(tmp_path)
    golden_save(fmt)
    assert sorted(p.name for p in (fmt / "golden").glob("*.png")) == sorted(FRAMES)
    assert golden_check(fmt) == []


@pytest.mark.slow
def test_style_colour_change_fails_and_names_the_frame(tmp_path):
    from vidkit.golden import golden_check, golden_save
    fmt = copy_format(tmp_path)
    golden_save(fmt)
    toml = fmt / "style.toml"
    text = toml.read_text(encoding="utf-8")
    assert 'road = "#3A3F47"' in text
    toml.write_text(text.replace('road = "#3A3F47"', 'road = "#B00020"'), encoding="utf-8")
    problems = golden_check(fmt)
    assert problems
    assert any(name in p.message or name in p.where for p in problems for name in FRAMES)
    assert not (Path(FIXTURE_FORMAT / "golden")).exists()  # the fixture itself is never touched


def test_golden_cli_needs_a_format(tmp_path, capsys):
    from vidkit.cli import main
    assert main(["golden", str(copy_format(tmp_path))]) == 1  # no golden frames yet
    assert "golden" in capsys.readouterr().err.lower()
