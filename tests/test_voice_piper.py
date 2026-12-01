import builtins
import importlib.util
import wave

import pytest

from vidkit.errors import VidkitError
from vidkit.voice import get_engine
from vidkit.voice.piper import model_dir

SPEAKER = "en_US-ljspeech-high"


def test_missing_model_folder_names_setup(tmp_path, monkeypatch):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    engine = get_engine("piper", tmp_path)
    with pytest.raises(VidkitError, match="setup.ps1") as exc:
        engine.synthesize("Hello.", "en", SPEAKER, tmp_path / "a.wav")
    assert f"{SPEAKER}.onnx" in str(exc.value)


def test_model_dir_uses_localappdata(tmp_path, monkeypatch):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    assert model_dir() == tmp_path / "vidkit" / "models" / "piper"


def test_piper_not_installed_names_setup(tmp_path, monkeypatch):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    folder = model_dir()
    folder.mkdir(parents=True)
    (folder / f"{SPEAKER}.onnx").write_bytes(b"x")
    (folder / f"{SPEAKER}.onnx.json").write_text("{}")
    real_import = builtins.__import__

    def fake_import(name, *a, **k):
        if name == "piper" or name.startswith("piper."):
            raise ImportError("no piper")
        return real_import(name, *a, **k)

    monkeypatch.setattr(builtins, "__import__", fake_import)
    with pytest.raises(VidkitError, match="setup.ps1"):
        get_engine("piper", tmp_path).synthesize("Hello.", "en", SPEAKER, tmp_path / "a.wav")


@pytest.mark.slow
def test_real_piper_synthesizes(tmp_path):
    if importlib.util.find_spec("piper") is None:
        pytest.skip("piper-tts is not installed (run setup.ps1)")
    if not (model_dir() / f"{SPEAKER}.onnx").is_file():
        pytest.skip(f"Piper model {SPEAKER} is not in {model_dir()} (run setup.ps1)")
    out = tmp_path / "good.wav"
    get_engine("piper", tmp_path).synthesize("Good morning, drivers.", "en", SPEAKER, out)
    with wave.open(str(out), "rb") as w:
        assert w.getnchannels() == 1
        assert w.getsampwidth() == 2
        secs = w.getnframes() / w.getframerate()
    assert 0.5 <= secs <= 5


@pytest.mark.parametrize("text", ["", "...", "   "])
def test_nothing_to_speak_is_plain_error(tmp_path, monkeypatch, text):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))  # no model: guard must come first
    with pytest.raises(VidkitError, match="nothing to speak"):
        get_engine("piper", tmp_path).synthesize(text, "en", SPEAKER, tmp_path / "a.wav")
