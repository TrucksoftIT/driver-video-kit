"""Finding outside programs (ffmpeg and friends) on PATH."""

from __future__ import annotations

import shutil
from pathlib import Path

from .errors import VidkitError

INSTALL_HINTS: dict[str, str] = {
    "ffmpeg": "winget install Gyan.FFmpeg",
    "ffprobe": "winget install Gyan.FFmpeg",
}


def require_tool(name: str) -> Path:
    found = shutil.which(name)
    if found is None:
        hint = INSTALL_HINTS.get(name)
        how = f" Install it with: {hint}" if hint else ""
        raise VidkitError(f"{name} was not found on this PC.{how}")
    return Path(found)
