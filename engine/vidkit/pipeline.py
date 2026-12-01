"""render_lesson: check, voice, render, mux, subtitles, frame sheet and report for one lesson.

Each language is independent. A problem in one language (Pidgin approval, length, a render
error) is written to check-report.md and the other language still renders. At the end a
VidkitError names every language that failed.
"""
from __future__ import annotations

import argparse
import shutil
from pathlib import Path

from .checker import LANGS, Problem, check_scene
from .cli import add_command
from .errors import VidkitError
from .frames import contact_sheet
from .kit import load_kit
from .mux import mux
from .report import write_report
from .scene import load_scene
from .script import assert_pcm_final_allowed, load_script
from .style import Style, load_style
from .subtitles import write_srt
from .timing import check_length

SHEET = "frames.png"
REPORT = "check-report.md"


def output_name(lang: str, draft: bool) -> str:
    return f"{lang}.draft.mp4" if draft else f"{lang}.mp4"


def render_lesson(lesson_dir: Path, format_dir: Path, langs: list[str], draft: bool,
                  out_root: Path, style_override: Style | None = None) -> list[Path]:
    from .motion import simulate
    from .pronounce import load_pronunciation
    from .render import render_silent  # imports Manim, which is slow; only load it to render
    from .voice import PRONUNCIATION_FILE, voice_lesson

    lesson_dir, format_dir, out_root = Path(lesson_dir), Path(format_dir), Path(out_root)
    bad = [lang for lang in langs if lang not in LANGS]
    if bad or not langs:
        raise VidkitError(f"Unknown language '{bad[0] if bad else ''}'. Use en, pcm or both.")
    for name in ("script.md", "scene.yaml"):
        if not (lesson_dir / name).is_file():
            raise VidkitError(f"No {name} found in {lesson_dir}.")
    style = style_override if style_override is not None else load_style(format_dir)
    script = load_script(lesson_dir / "script.md")
    scene = load_scene(lesson_dir / "scene.yaml")
    kit = load_kit(format_dir)

    out_dir = out_root / script.lesson
    report = out_dir / REPORT
    problems = check_scene(scene, script, style, kit)
    if problems:
        write_report(report, script.lesson, problems, [])
        raise VidkitError(f"The lesson did not pass the check. The problems are listed in {report}.")
    from .simcheck import check_motion
    warnings = check_motion(scene, script, style, kit)
    out_dir.mkdir(parents=True, exist_ok=True)
    for name in ("script.md", "scene.yaml"):
        shutil.copyfile(lesson_dir / name, out_dir / name)

    table = load_pronunciation(PRONUNCIATION_FILE)
    written: list[Path] = []
    failed: list[str] = []
    try:
        for lang in langs:
            try:
                if lang == "pcm" and not draft:
                    assert_pcm_final_allowed(script)
                timeline = voice_lesson(lesson_dir, script, style, lang, table)
                too_long = check_length(timeline, style, draft)
                if too_long:
                    problems += too_long
                    failed.append(lang)
                    continue
                traj = simulate(scene, kit, timeline, style.fps)
                video = out_dir / output_name(lang, draft)
                silent = render_silent(scene=scene, kit=kit, style=style, traj=traj, timeline=timeline,
                                       lang=lang, draft=draft, work_dir=out_dir / f".render-{lang}",
                                       out=out_dir / f".{lang}.silent.mp4")
                try:
                    mux(silent, timeline, style, video)
                finally:
                    silent.unlink(missing_ok=True)
                write_srt(timeline, script, out_dir / f"{lang}.srt")
                if not written:
                    contact_sheet(video, out_dir / SHEET)
                written.append(video)
            except VidkitError as e:
                problems.append(Problem(lang, str(e)))
                failed.append(lang)
            except Exception as e:  # noqa: BLE001  a kit, Manim or file error must not stop the other language
                problems.append(Problem(lang, f"{type(e).__name__}: {e}"))
                failed.append(lang)
    finally:
        write_report(report, script.lesson, problems, written, warnings)
    if failed:
        details = " ".join(f"{p.where}: {p.message}" for p in problems)
        raise VidkitError(f"Could not render {', '.join(failed)}. {details} See {report}.")
    return written


def _setup(p: argparse.ArgumentParser) -> None:
    p.add_argument("lesson_dir", type=Path)
    p.add_argument("--format", dest="format_dir", type=Path, required=True)
    p.add_argument("--lang", choices=["en", "pcm", "both"], default="both")
    p.add_argument("--draft", action="store_true", help="quick 1280x720 render with a DRAFT mark")
    p.add_argument("--out", type=Path, default=Path("videos"), help="output folder (default: videos)")


def _run(args: argparse.Namespace) -> int:
    langs = list(LANGS) if args.lang == "both" else [args.lang]
    for path in render_lesson(args.lesson_dir, args.format_dir, langs, args.draft, args.out):
        print(path)
    return 0


add_command("render", "Render a lesson to video in English and Pidgin.", _setup, _run)
