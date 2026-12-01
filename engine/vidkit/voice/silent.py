"""Silent engine: a quiet wav whose length follows the word count. For golden frames and tests."""
from __future__ import annotations

import wave
from pathlib import Path

RATE = 24000


class SilentEngine:
    name = "silent"

    def synthesize(self, text: str, lang: str, speaker: str, out: Path) -> None:
        seconds = max(0.6, len(text.split()) / 2.3)
        frames = int(round(seconds * RATE))
        with wave.open(str(out), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(RATE)
            w.writeframes(b"\x00\x00" * frames)
