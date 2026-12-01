"""Reads a format's style.toml into one frozen Style object."""

from __future__ import annotations

import tomllib
from dataclasses import dataclass
from pathlib import Path

from .errors import VidkitError


@dataclass(frozen=True)
class Style:
    name: str
    width: int
    height: int
    fps: int
    draft_width: int
    draft_height: int
    colours: dict[str, str]
    font_path: Path
    caption_max_words: dict[str, int]
    tag_max_words: dict[str, int]
    max_captions: int
    max_tags: int
    max_highlights: int
    length_min: float
    length_max: float
    length_cap: float
    line_gap: float
    voice: dict[str, dict[str, str]]
    music_path: Path | None
    music_volume_db: float


def _need(table: dict, key: str, where: str):
    if key not in table:
        raise VidkitError(f"style.toml is missing '{key}' in [{where}].")
    return table[key]


def load_style(format_dir: Path) -> Style:
    format_dir = Path(format_dir)
    path = format_dir / "style.toml"
    if not path.is_file():
        raise VidkitError(f"No style.toml found in {format_dir}.")
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except tomllib.TOMLDecodeError as e:
        raise VidkitError(f"style.toml could not be read: {e}") from e

    video = _need(data, "video", "root")
    draft = _need(data, "draft", "root")
    text = _need(data, "text", "root")
    limits = _need(data, "limits", "root")
    length = _need(data, "length", "root")
    audio = data.get("audio", {})
    music = audio.get("music")

    return Style(
        name=_need(data, "name", "root"),
        width=_need(video, "width", "video"),
        height=_need(video, "height", "video"),
        fps=_need(video, "fps", "video"),
        draft_width=_need(draft, "width", "draft"),
        draft_height=_need(draft, "height", "draft"),
        colours=dict(_need(data, "colours", "root")),
        font_path=(format_dir / _need(text, "font", "text")).resolve(),
        caption_max_words=dict(_need(text, "caption_max_words", "text")),
        tag_max_words=dict(_need(text, "tag_max_words", "text")),
        max_captions=_need(limits, "max_captions", "limits"),
        max_tags=_need(limits, "max_tags", "limits"),
        max_highlights=_need(limits, "max_highlights", "limits"),
        length_min=_need(length, "min", "length"),
        length_max=_need(length, "max", "length"),
        length_cap=_need(length, "cap", "length"),
        line_gap=_need(audio, "line_gap", "audio"),
        voice={k: dict(v) for k, v in _need(audio, "voice", "audio").items()},
        music_path=(format_dir / music).resolve() if music else None,
        music_volume_db=audio.get("music_volume_db", -22.0),
    )
