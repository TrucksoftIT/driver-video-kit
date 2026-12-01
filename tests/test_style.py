import pytest

from vidkit.errors import VidkitError
from vidkit.style import load_style


def test_load_style_reads_limits(test_format_dir):
    s = load_style(test_format_dir)
    assert (s.width, s.height, s.fps) == (1920, 1080, 30)
    assert (s.draft_width, s.draft_height) == (1280, 720)
    assert s.caption_max_words == {"en": 7, "pcm": 9}
    assert s.tag_max_words == {"en": 3, "pcm": 4}
    assert (s.max_captions, s.max_tags, s.max_highlights) == (1, 2, 1)
    assert (s.length_min, s.length_max, s.length_cap) == (60, 120, 180)
    assert s.line_gap == 0.3
    assert s.music_path is None
    assert s.font_path.is_absolute()
    assert s.font_path.name == "Inter-Regular.ttf"
    assert s.font_path.is_file()
    assert s.voice["pcm"]["speaker"] == "default"
    assert s.colours["hero"] == "#F28C28"


def test_load_style_missing_file_is_plain_error(tmp_path):
    with pytest.raises(VidkitError, match="style.toml"):
        load_style(tmp_path)


def test_load_style_missing_key_names_the_key(tmp_path):
    (tmp_path / "style.toml").write_text('name = "x"\n', encoding="utf-8")
    with pytest.raises(VidkitError, match="video"):
        load_style(tmp_path)
