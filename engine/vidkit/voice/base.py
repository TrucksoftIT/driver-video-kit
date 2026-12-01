"""Voice engine contract and registry."""
from __future__ import annotations

from pathlib import Path
from typing import Callable, Protocol

from ..errors import VidkitError


class VoiceEngine(Protocol):
    name: str

    def synthesize(self, text: str, lang: str, speaker: str, out: Path) -> None:
        """Write a mono 16-bit PCM wav of the spoken text to out."""
        ...


_REGISTRY: dict[str, Callable[[Path], VoiceEngine]] = {}


def register_engine(name: str, factory: Callable[[Path], VoiceEngine]) -> None:
    _REGISTRY[name] = factory


def unregister_engine(name: str) -> None:
    _REGISTRY.pop(name, None)


def get_engine(name: str, lesson_dir: Path) -> VoiceEngine:
    if name not in _REGISTRY:
        known = ", ".join(sorted(_REGISTRY)) or "none"
        raise VidkitError(f"Unknown voice engine '{name}'. Known engines: {known}.")
    return _REGISTRY[name](Path(lesson_dir))
