from pathlib import Path

import pytest

from vidkit.errors import VidkitError
from vidkit.scene import Beat
from vidkit.script import Line, Script
from vidkit.style import load_style
from vidkit.subtitles import write_srt
from vidkit.timing import LineTime, Timeline, beat_start, build_timeline, check_length

FIXTURE = Path(__file__).parent / "fixtures" / "test_format"


def _tl(lang="en"):
    return build_timeline(
        lang, ["a", "b"], {"a": Path("a.wav"), "b": Path("b.wav")},
        {"a": 2.0, "b": 3.0}, gap=0.3,
    )


def _beat(line="b", at=0.4):
    return Beat(line=line, at=at, actions=[], caption=None, tags=[], highlight=None)


def _long(lang, seconds):
    return Timeline(lang, [LineTime("a", 0.0, seconds - 1.0, Path("a.wav"))], seconds)


def test_starts_and_total():
    tl = _tl()
    assert [lt.start for lt in tl.lines] == [pytest.approx(0.5), pytest.approx(2.8)]
    assert tl.lines[0].end == pytest.approx(2.5)
    assert tl.total == pytest.approx(2.8 + 3.0 + 1.0)


def test_bad_inputs():
    with pytest.raises(VidkitError, match="a"):
        build_timeline("en", ["a"], {"a": Path("a.wav")}, {}, 0.3)
    with pytest.raises(VidkitError, match="audio file"):
        build_timeline("en", ["a"], {}, {"a": 1.0}, 0.3)
    for bad in (0.0, -1.0):
        with pytest.raises(VidkitError, match="Line a .*not positive"):
            build_timeline("en", ["a"], {"a": Path("a.wav")}, {"a": bad}, 0.3)
    with pytest.raises(VidkitError, match="Line a has no audio length"):
        build_timeline("en", ["a"], {"a": Path("a.wav")}, {}, 0.3)


def test_beat_start():
    assert beat_start(_tl(), _beat()) == pytest.approx(3.2)
    with pytest.raises(VidkitError, match="zzz"):
        beat_start(_tl(), _beat(line="zzz"))


def test_srt(tmp_path):
    script = Script("l", "t", None, [
        Line("a", "Slow down.", "Slow down o. É dey sweet", ""),
        Line("b", "Keep right.", "Keep right o", ""),
    ])
    out = tmp_path / "x.srt"
    write_srt(_tl("pcm"), script, out)
    raw = out.read_bytes()
    assert not raw.startswith(b"\xef\xbb\xbf")
    text = raw.decode("utf-8")
    assert text.startswith("1\n00:00:00,500 --> 00:00:02,500\nSlow down o. É dey sweet\n\n2\n")
    assert "00:00:02,800 --> 00:00:05,800" in text


def test_length_ok_and_problems():
    style = load_style(FIXTURE)
    assert check_length(_long("en", 90), style) == []
    p = check_length(_long("pcm", 130), style)
    assert len(p) == 1 and p[0].where == "pcm"
    assert "130" in p[0].message and "120" in p[0].message and "too long" in p[0].message
    p = check_length(_long("en", 200), style)
    assert len(p) == 1 and "hard cap" in p[0].message
    p = check_length(_long("en", 30), style)
    assert len(p) == 1 and "too short" in p[0].message


def test_length_rounding_and_cap_message():
    style = load_style(FIXTURE)
    m = check_length(_long("en", 120.4), style)[0].message
    assert "121" in m and "120" in m
    m = check_length(_long("en", 59.6), style)[0].message
    assert "59 " in m and "60" in m and "too short" in m
    assert "131" in check_length(_long("pcm", 130.4), style)[0].message
    m = check_length(_long("en", 200), style)[0].message
    assert "200" in m and "180" in m and "hard cap" in m


def test_srt_missing_line_raises(tmp_path):
    script = Script("l", "t", None, [Line("a", "x", "y", "")])
    with pytest.raises(VidkitError, match="b"):
        write_srt(_tl(), script, tmp_path / "x.srt")


def test_srt_millisecond_rounding(tmp_path):
    script = Script("l", "t", None, [Line("a", "x", "y", "")])
    for start, want in ((2.0004, "00:00:02,000"), (2.0006, "00:00:02,001")):
        tl = Timeline("en", [LineTime("a", start, 5.0, Path("a.wav"))], 6.0)
        out = tmp_path / "r.srt"
        write_srt(tl, script, out)
        assert out.read_text(encoding="utf-8").splitlines()[1].startswith(want)
