"""Voice layer: turn each script line into a wav and build the timeline from the wav lengths."""
from __future__ import annotations

import argparse
from pathlib import Path

from ..cli import add_command
from ..errors import VidkitError
from ..pronounce import apply_pronunciation, load_pronunciation
from ..script import Script, load_script
from ..style import Style, load_style
from ..timing import Timeline, build_timeline
from .base import VoiceEngine, get_engine, register_engine, unregister_engine
from .cache import synthesize_cached, wav_seconds
from . import piper as _piper  # noqa: F401  (registers the 'piper' engine)
from .recorded import RecordedEngine
from .silent import SilentEngine

register_engine("recorded", RecordedEngine)
register_engine("silent", lambda lesson_dir: SilentEngine())

__all__ = ["VoiceEngine", "get_engine", "register_engine", "unregister_engine", "voice_lesson"]

PRONUNCIATION_FILE = Path(__file__).resolve().parents[3] / "glossary" / "pronunciation.yaml"


def voice_lesson(lesson_dir: Path, script: Script, style: Style, lang: str,
                 pronunciation: dict | None = None) -> Timeline:
    lesson_dir = Path(lesson_dir)
    cfg = style.voice.get(lang)
    if not cfg:
        raise VidkitError(f"The format has no voice settings for language '{lang}'.")
    for key in ("engine", "speaker"):
        if not cfg.get(key):
            raise VidkitError(f"The voice settings for language '{lang}' are missing '{key}'.")
    engine = get_engine(cfg["engine"], lesson_dir)
    speaker = cfg["speaker"]
    table = pronunciation or {}

    if isinstance(engine, RecordedEngine):
        wavs = engine.prepare(script, lang)
    else:
        wavs = {}
        for line in script.lines:
            text = apply_pronunciation(getattr(line, lang), lang, table)
            wavs[line.id] = synthesize_cached(engine, lesson_dir, text, lang, speaker, line.id)
    ids = [line.id for line in script.lines]
    durations = {i: wav_seconds(wavs[i]) for i in ids}
    return build_timeline(lang, ids, wavs, durations, style.line_gap)


def _setup(p: argparse.ArgumentParser) -> None:
    p.add_argument("lesson_dir", type=Path)
    p.add_argument("--format", dest="format_dir", type=Path, required=True)
    p.add_argument("--lang", choices=["en", "pcm", "both"], default="both")


def _run(args: argparse.Namespace) -> int:
    lesson = Path(args.lesson_dir)
    if not (lesson / "script.md").is_file():
        raise VidkitError(f"No script.md found in {lesson}.")
    style = load_style(args.format_dir)
    script = load_script(lesson / "script.md")
    table = load_pronunciation(PRONUNCIATION_FILE)
    for lang in (["en", "pcm"] if args.lang == "both" else [args.lang]):
        tl = voice_lesson(lesson, script, style, lang, table)
        print(f"{lang}: {len(tl.lines)} lines, {tl.total:.1f} seconds")
    return 0


add_command("voice", "Voice a lesson's script lines.", _setup, _run)
