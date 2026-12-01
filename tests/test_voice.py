import dataclasses
import shutil
import wave
from pathlib import Path

import pytest

from vidkit.cli import main
from vidkit.errors import VidkitError
from vidkit.pronounce import apply_pronunciation, load_pronunciation
from vidkit.script import Line, Script
from vidkit.style import load_style
from vidkit.voice import get_engine, register_engine, unregister_engine, voice_lesson
from vidkit.voice.recorded import RecordedEngine

TABLE = {"en": {"FRSC": "F R S C", "km/h": "kilometres per hour"}, "pcm": {"FRSC": "F R S C"}}


def make_script(texts=("Keep to the right.", "Slow down at the bend.", "Always wear a seat belt.")):
    lines = [Line(f"L{i + 1}", t, t + " o", "src") for i, t in enumerate(texts)]
    return Script("l1", "Test", "Someone", lines)


def make_style(test_format_dir, engine="fake"):
    style = load_style(test_format_dir)
    voice = {k: {**v, "engine": engine} for k, v in style.voice.items()}
    return dataclasses.replace(style, voice=voice)


def wav_seconds(path):
    with wave.open(str(path), "rb") as w:
        return w.getnframes() / w.getframerate()


def test_pronunciation_whole_word_and_slash():
    assert apply_pronunciation("FRSC says 50 km/h", "en", TABLE) == "F R S C says 50 kilometres per hour"
    assert apply_pronunciation("FRSCX and xFRSC", "en", TABLE) == "FRSCX and xFRSC"
    assert apply_pronunciation("frsc", "en", TABLE) == "frsc"
    assert apply_pronunciation("hello", "tw", TABLE) == "hello"


def test_load_pronunciation_missing_is_empty(tmp_path):
    assert load_pronunciation(tmp_path / "nope.yaml") == {}


def test_repo_pronunciation_file():
    table = load_pronunciation(Path(__file__).parent.parent / "glossary" / "pronunciation.yaml")
    assert table["en"]["km/h"] == "kilometres per hour"
    assert table["pcm"]["FRSC"] == "F R S C"


def test_voice_lesson_durations_match_wavs(tmp_path, test_format_dir, fake_engine):
    script, style = make_script(), make_style(test_format_dir)
    tl = voice_lesson(tmp_path, script, style, "en")
    assert [lt.id for lt in tl.lines] == ["L1", "L2", "L3"]
    for lt, line in zip(tl.lines, script.lines):
        assert lt.end - lt.start == pytest.approx(wav_seconds(lt.wav), abs=1e-3)
        assert lt.end - lt.start == pytest.approx(len(line.en) * 0.05, abs=1e-3)
        assert lt.wav.parent == tmp_path / ".voice_cache"


def test_cache_second_run_and_one_edit(tmp_path, test_format_dir, fake_engine):
    style = make_style(test_format_dir)
    voice_lesson(tmp_path, make_script(), style, "en")
    assert len(fake_engine.calls) == 3
    voice_lesson(tmp_path, make_script(), style, "en")
    assert len(fake_engine.calls) == 3
    voice_lesson(tmp_path, make_script(("Keep to the right.", "Slow down a lot.", "Always wear a seat belt.")),
                 style, "en")
    assert len(fake_engine.calls) == 4
    assert not list((tmp_path / ".voice_cache").glob("*.tmp*"))
    assert sorted(f.suffix for f in (tmp_path / ".voice_cache").iterdir()) == [".wav"] * 4


def test_pronunciation_applied_before_engine(tmp_path, test_format_dir, fake_engine):
    script = make_script(("FRSC says 50 km/h",))
    voice_lesson(tmp_path, script, make_style(test_format_dir), "en", pronunciation=TABLE)
    assert fake_engine.calls == ["F R S C says 50 kilometres per hour"]


def test_missing_language_entry(tmp_path, test_format_dir, fake_engine):
    style = make_style(test_format_dir)
    style = dataclasses.replace(style, voice={"en": style.voice["en"]})
    with pytest.raises(VidkitError, match="pcm"):
        voice_lesson(tmp_path, make_script(), style, "pcm")


def test_unknown_engine(tmp_path):
    with pytest.raises(VidkitError, match="nonesuch"):
        get_engine("nonesuch", tmp_path)


def test_unregister(tmp_path):
    register_engine("temp", lambda d: None)
    unregister_engine("temp")
    unregister_engine("temp")
    with pytest.raises(VidkitError):
        get_engine("temp", tmp_path)


def test_recorded_lists_missing(tmp_path, test_format_dir):
    script = make_script()
    (tmp_path / "en").mkdir()
    (tmp_path / "en" / "L1.wav").write_bytes(b"x")
    with pytest.raises(VidkitError) as e:
        RecordedEngine(tmp_path).prepare(script, "en")
    msg = str(e.value)
    assert "L2.wav" in msg and "L3.wav" in msg and "L1.wav" not in msg
    assert "Slow down at the bend." in msg and "Always wear a seat belt." in msg
    with pytest.raises(VidkitError, match="L2.wav"):
        voice_lesson(tmp_path, script, make_style(test_format_dir, "recorded"), "en")


def test_recorded_uses_files(tmp_path, test_format_dir, fake_engine):
    script = make_script()
    (tmp_path / "en").mkdir()
    for line in script.lines:
        fake_engine.synthesize(line.en, "en", "x", tmp_path / "en" / f"{line.id}.wav")
    tl = voice_lesson(tmp_path, script, make_style(test_format_dir, "recorded"), "en")
    assert tl.lines[0].wav == tmp_path / "en" / "L1.wav"
    assert tl.lines[1].end - tl.lines[1].start == pytest.approx(len(script.lines[1].en) * 0.05, abs=1e-3)


def test_silent_engine(tmp_path, test_format_dir):
    script = make_script(("Hi", "one two three four five six seven eight nine ten eleven twelve thirteen"))
    style = make_style(test_format_dir, "silent")
    tl = voice_lesson(tmp_path, script, style, "en")
    assert tl.lines[0].end - tl.lines[0].start == pytest.approx(0.6, abs=1e-3)
    assert tl.lines[1].end - tl.lines[1].start == pytest.approx(13 / 2.3, abs=1e-3)
    with wave.open(str(tl.lines[0].wav), "rb") as w:
        assert (w.getnchannels(), w.getsampwidth(), w.getframerate()) == (1, 2, 24000)
        assert set(w.readframes(w.getnframes())) == {0}
    b = tmp_path / "again.wav"
    get_engine("silent", tmp_path).synthesize(script.lines[1].en, "en", "x", b)
    assert b.read_bytes() == tl.lines[1].wav.read_bytes()


def test_cli_voice(tmp_path, test_format_dir, capsys):
    lesson = Path(__file__).parent / "fixtures" / "lesson_ok"
    fmt = tmp_path / "fmt"
    shutil.copytree(test_format_dir, fmt)
    toml = (fmt / "style.toml").read_text().replace('engine = "test"', 'engine = "silent"')
    (fmt / "style.toml").write_text(toml)
    work = tmp_path / "lesson"
    shutil.copytree(lesson, work)
    assert main(["voice", str(work), "--format", str(fmt), "--lang", "both"]) == 0
    out = capsys.readouterr().out.strip().splitlines()
    assert len(out) == 2
    assert out[0].startswith("en") and out[1].startswith("pcm")
    assert "lines" in out[0] and "seconds" in out[0]


def test_missing_engine_or_speaker_key(tmp_path, test_format_dir, fake_engine):
    style = make_style(test_format_dir)
    no_speaker = dataclasses.replace(style, voice={"en": {"engine": "fake"}, "pcm": style.voice["pcm"]})
    with pytest.raises(VidkitError, match="en.*speaker"):
        voice_lesson(tmp_path, make_script(), no_speaker, "en")
    no_engine = dataclasses.replace(style, voice={"en": {"speaker": "x"}, "pcm": style.voice["pcm"]})
    with pytest.raises(VidkitError, match="en.*engine"):
        voice_lesson(tmp_path, make_script(), no_engine, "en")


def test_tmp_name_ends_in_wav(tmp_path, test_format_dir):
    seen = []

    class Spy:
        name = "spy"

        def synthesize(self, text, lang, speaker, out):
            seen.append(out.name)
            get_engine("silent", tmp_path).synthesize(text, lang, speaker, out)

    register_engine("spy", lambda d: Spy())
    try:
        voice_lesson(tmp_path, make_script(("Hi",)), make_style(test_format_dir, "spy"), "en")
    finally:
        unregister_engine("spy")
    assert seen and seen[0].endswith(".tmp.wav")


def test_pronunciation_odd_yaml_keys(tmp_path):
    f = tmp_path / "p.yaml"
    f.write_text("pcm:\n  no: nor\n  50: fifty\n  yes: yeah\n", encoding="utf-8")
    table = load_pronunciation(f)
    assert apply_pronunciation("e no good, 50 yes", "pcm", table) == "e nor good, fifty yeah"


def test_pronunciation_section_not_mapping():
    with pytest.raises(VidkitError, match="en"):
        apply_pronunciation("hi", "en", {"en": ["a", "b"]})


def test_junk_engine_output_not_cached(tmp_path, test_format_dir):
    class Junk:
        name = "junk"

        def synthesize(self, text, lang, speaker, out):
            out.write_bytes(b"not a wav")

    register_engine("junk", lambda d: Junk())
    try:
        with pytest.raises(VidkitError, match="junk.*L1|L1.*junk"):
            voice_lesson(tmp_path, make_script(), make_style(test_format_dir, "junk"), "en")
    finally:
        unregister_engine("junk")
    assert list((tmp_path / ".voice_cache").iterdir()) == []


def test_engine_crash_is_wrapped_with_engine_and_line(tmp_path):
    class Boom:
        name = "boom"

        def synthesize(self, text, lang, speaker, out):
            out.write_bytes(b"partial")
            raise RuntimeError("kaput")

    from vidkit.voice.cache import synthesize_cached
    with pytest.raises(VidkitError, match="boom.*L7") as exc:
        synthesize_cached(Boom(), tmp_path, "hi", "en", "s", "L7")
    assert isinstance(exc.value.__cause__, RuntimeError)
    assert list((tmp_path / ".voice_cache").iterdir()) == []


def test_voice_lesson_gets_engine_once_per_language(tmp_path, test_format_dir, fake_engine):
    calls = []
    register_engine("counted", lambda d: (calls.append(1), fake_engine)[1])
    try:
        voice_lesson(tmp_path, make_script(), make_style(test_format_dir, "counted"), "en")
    finally:
        unregister_engine("counted")
    assert len(calls) == 1
