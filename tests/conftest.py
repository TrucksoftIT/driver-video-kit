from pathlib import Path

import pytest


@pytest.fixture(autouse=True, scope="session")
def _own_cache_dir(tmp_path_factory):
    """Tests never read or write the user's real vidkit cache (font check results)."""
    import os
    old = os.environ.get("VIDKIT_CACHE_DIR")
    os.environ["VIDKIT_CACHE_DIR"] = str(tmp_path_factory.mktemp("vidkit-cache"))
    yield
    if old is None:
        os.environ.pop("VIDKIT_CACHE_DIR", None)
    else:
        os.environ["VIDKIT_CACHE_DIR"] = old


@pytest.fixture
def test_format_dir() -> Path:
    return Path(__file__).parent / "fixtures" / "test_format"


@pytest.fixture
def fake_engine():
    """Registers an engine called 'fake': a sine wav of len(text) * 0.05 seconds. Counts calls."""
    import math
    import struct
    import wave

    from vidkit.voice import register_engine, unregister_engine

    class FakeEngine:
        name = "fake"

        def __init__(self) -> None:
            self.calls: list[str] = []

        def synthesize(self, text, lang, speaker, out) -> None:
            self.calls.append(text)
            rate = 24000
            n = int(round(len(text) * 0.05 * rate))
            with wave.open(str(out), "wb") as w:
                w.setnchannels(1)
                w.setsampwidth(2)
                w.setframerate(rate)
                w.writeframes(b"".join(
                    struct.pack("<h", int(8000 * math.sin(2 * math.pi * 440 * i / rate))) for i in range(n)))

    engine = FakeEngine()
    register_engine("fake", lambda lesson_dir: engine)
    yield engine
    unregister_engine("fake")
