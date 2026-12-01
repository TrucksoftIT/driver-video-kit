"""Piper engine: free, local English voice. Models live in the vidkit/models/piper folder under LOCALAPPDATA."""
from __future__ import annotations

import os
import wave
from pathlib import Path

from ..errors import VidkitError


def model_dir() -> Path:
    base = os.environ.get("LOCALAPPDATA")
    root = Path(base) if base else Path.home() / "AppData" / "Local"
    return root / "vidkit" / "models" / "piper"


class PiperEngine:
    name = "piper"

    def __init__(self) -> None:
        self._voices: dict[str, object] = {}

    def _load(self, speaker: str):
        if speaker in self._voices:
            return self._voices[speaker]
        folder = model_dir()
        for fname in (f"{speaker}.onnx", f"{speaker}.onnx.json"):
            if not (folder / fname).is_file():
                raise VidkitError(
                    f"The Piper voice file {fname} is missing from {folder}. Run setup.ps1 to download it.")
        try:
            from piper import PiperVoice
        except ImportError:
            raise VidkitError("The Piper voice package is not installed. Run setup.ps1 to install it.") from None
        voice = PiperVoice.load(str(folder / f"{speaker}.onnx"))
        self._voices[speaker] = voice
        return voice

    def synthesize(self, text: str, lang: str, speaker: str, out: Path) -> None:
        if not any(ch.isalnum() for ch in text):
            raise VidkitError("This line has nothing to speak. Add words to it, or leave it out.")
        voice = self._load(speaker)
        with wave.open(str(out), "wb") as w:
            voice.synthesize_wav(text, w)


from .base import register_engine  # noqa: E402

register_engine("piper", lambda lesson_dir: PiperEngine())
