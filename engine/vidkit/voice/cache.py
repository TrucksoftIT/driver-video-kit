"""Voice cache: one wav per (engine, speaker, final text)."""
from __future__ import annotations

import hashlib
import os
import wave
from pathlib import Path

from ..errors import VidkitError


def cache_key(engine: str, speaker: str, text: str) -> str:
    return hashlib.sha256("\x1f".join((engine, speaker, text)).encode("utf-8")).hexdigest()


def cache_path(lesson_dir: Path, key: str) -> Path:
    return Path(lesson_dir) / ".voice_cache" / f"{key}.wav"


def synthesize_cached(engine, lesson_dir: Path, text: str, lang: str, speaker: str,
                      line_id: str = "?") -> Path:
    """Return the cached wav, making it first if needed. Writes to a temp file, then renames."""
    final = cache_path(lesson_dir, cache_key(engine.name, speaker, text))
    if final.is_file():
        return final
    final.parent.mkdir(parents=True, exist_ok=True)
    tmp = final.with_name(final.stem + ".tmp.wav")
    try:
        try:
            engine.synthesize(text, lang, speaker, tmp)
        except VidkitError:
            raise
        except Exception as e:
            raise VidkitError(
                f"The voice engine '{engine.name}' failed on line {line_id}: {e}") from e
        if not tmp.is_file():
            raise VidkitError(f"The voice engine '{engine.name}' did not write any audio.")
        try:
            with wave.open(str(tmp), "rb"):
                pass
        except (wave.Error, EOFError) as e:
            raise VidkitError(
                f"The voice engine '{engine.name}' made audio that is not a valid wav for line {line_id}: {e}"
            ) from e
        os.replace(tmp, final)
    finally:
        if tmp.exists():
            tmp.unlink()
    return final


def wav_seconds(path: Path) -> float:
    try:
        with wave.open(str(path), "rb") as w:
            return w.getnframes() / float(w.getframerate())
    except (wave.Error, EOFError) as e:
        raise VidkitError(f"Could not read the audio file {path}: {e}") from e
