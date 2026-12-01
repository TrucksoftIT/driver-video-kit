import shutil
from pathlib import Path

import pytest

from vidkit.errors import VidkitError

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture(autouse=True)
def manim_media(tmp_path):
    from manim import tempconfig
    with tempconfig({"media_dir": str(tmp_path / "manim-media")}):
        yield


def setup(tmp_path: Path, **length) -> tuple[Path, Path]:
    fmt = tmp_path / "format"
    shutil.copytree(FIXTURES / "test_format", fmt, ignore=shutil.ignore_patterns("__pycache__", "examples"))
    toml = fmt / "style.toml"
    text = toml.read_text(encoding="utf-8")
    for key, value in length.items():
        import re
        text = re.sub(rf"^{key} = .*$", f"{key} = {value}", text, flags=re.M)
    toml.write_text(text, encoding="utf-8")
    lesson = tmp_path / "lesson"
    shutil.copytree(FIXTURES / "lesson_short", lesson)
    return fmt, lesson


def test_short_final_still_reports_too_short(tmp_path):
    from vidkit.pipeline import render_lesson
    fmt, lesson = setup(tmp_path)  # minimum is 60 s, the lesson is a few seconds
    with pytest.raises(VidkitError, match="too short"):
        render_lesson(lesson, fmt, ["en"], False, tmp_path / "out")


def test_too_long_draft_still_reports_too_long(tmp_path):
    from vidkit.pipeline import render_lesson
    fmt, lesson = setup(tmp_path, min=0, max=1)
    with pytest.raises(VidkitError, match="too long"):
        render_lesson(lesson, fmt, ["en"], True, tmp_path / "out")


@pytest.mark.slow
def test_short_draft_renders_without_a_too_short_problem(tmp_path):
    from vidkit.pipeline import render_lesson
    fmt, lesson = setup(tmp_path)
    videos = render_lesson(lesson, fmt, ["en"], True, tmp_path / "out")
    assert videos[0].is_file()
    assert "too short" not in (videos[0].parent / "check-report.md").read_text(encoding="utf-8")
