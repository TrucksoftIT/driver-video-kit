"""Recorded engine: uses wav files a person recorded, at <lesson_dir>/<lang>/<line-id>.wav."""
from __future__ import annotations

from pathlib import Path

from ..errors import VidkitError


class RecordedEngine:
    name = "recorded"

    def __init__(self, lesson_dir: Path) -> None:
        self.lesson_dir = Path(lesson_dir)

    def prepare(self, script, lang: str) -> dict[str, Path]:
        """Return line id -> wav path. Raise listing every missing file and its line text."""
        files: dict[str, Path] = {}
        missing: list[str] = []
        for line in script.lines:
            path = self.lesson_dir / lang / f"{line.id}.wav"
            if path.is_file():
                files[line.id] = path
            else:
                missing.append(f"  {path}  (line {line.id}: {getattr(line, lang)})")
        if missing:
            raise VidkitError(f"Recorded audio is missing for {len(missing)} line(s) in {lang}:\n" + "\n".join(missing))
        return files

    def synthesize(self, text: str, lang: str, speaker: str, out: Path) -> None:
        raise VidkitError("The recorded engine does not make audio. Put your recordings in the lesson folder.")
