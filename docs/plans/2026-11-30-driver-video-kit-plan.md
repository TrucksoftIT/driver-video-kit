# Driver Video Kit Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a local, free kit (shared Manim engine + `video-format-maker` skill + `driver-training-video` skill + Windows setup guide) that turns lesson content into consistent English and Pidgin driver training videos.

**Architecture:** A Python package `vidkit` (engine/vidkit) owns the plumbing: style loading, script and scene parsing, the checker, timing, voice, movement simulation, Manim rendering, ffmpeg muxing and frame tools. Each format is a folder (`formats/<name>/`) holding a style file and a kit of building blocks; skills are thin instructions that drive the `vidkit` CLI. The driver format is produced by running the format maker on the reference reel.

**Tech Stack:** Python 3.12, Manim Community Edition (Cairo renderer, Pango text), ffmpeg, PyYAML, Pillow, NumPy, pytest, PowerShell for setup scripts, one local TTS engine per language picked in Task 1.

**Spec:** `docs/specs/2026-11-30-driver-video-kit-design.md` (read it before any task).

## Global Constraints

- Everything runs locally and free: no cloud APIs, no API keys, no paid licences.
- Windows 10/11 with Claude Code is the target; every path must work with spaces in it.
- Canvas 1920x1080 at 30 fps; draft 1280x720 with a visible DRAFT mark, files named `<lang>.draft.mp4`.
- Languages exactly `en` and `pcm`. Every caption, tag and script line carries both.
- Nigeria: traffic keeps right; rules come only from the colleague's lesson content (FRSC Highway Code).
- Checker defaults: caption max 7 words en / 9 pcm; tag max 3 en / 4 pcm; max 1 caption, 2 tags, 1 highlight at once; length 60 to 120 s, hard cap 180 s; line gap 0.3 s.
- Output per lesson: `videos/<slug>/{en.mp4, pcm.mp4, en.srt, pcm.srt, script.md, scene.yaml, frames.png, check-report.md}`.
- Final Pidgin render refuses to run while `pcm_approved_by` is empty.
- Audio loudness-normalised with ffmpeg `loudnorm` to -16 LUFS; video H.264 + AAC MP4. Background music is off by default.
- Bundle only fonts, models and libraries whose licence allows company use; list each in `THIRD_PARTY_LICENCES.md`.
- Copy style only from references, never their footage, logos, characters, music or voice.
- **Git: Samuel has not authorised commits. Every "Stage" step is `git add` only. Never commit or push.**
- User-facing text (guides, errors, skill reports) in plain English, short sentences, no em dashes.

## Review Focus

1. Captions and tags with `&`, `<`, `'`, `₦` or `%` (common in Pidgin and money examples) must render literally, not crash Pango markup. Test added to Task 8.
2. A lesson folder under a path with spaces (`C:\Users\Trucksoft IT\...`) must render; every subprocess call passes args as a list. Test added to Task 8.
3. ffmpeg missing, or a voice model not downloaded, must give one plain sentence saying what to install, not a stack trace. Tests added to Task 2 (`require_tool`) and Task 6 (missing model).
4. A `merge` with no safe gap must make the vehicle wait at the end of the slip road; vehicles never overlap. Test added to Task 7.
5. Pidgin voice running much longer than English must fail the length check naming the language and its length, while the English video still renders. Test added to Task 5.

---

### Task 1: Voice test (spike, throwaway code)

**Files:**
- Create: `spikes/voice/run_voice_test.py`, `spikes/voice/report.md`, `spikes/voice/DECISION.md`

**Interfaces:**
- Produces: `DECISION.md` naming, per language, `engine`, `speaker`, model download source, licence. Task 6 implements exactly these engines.

- [ ] **Step 1: Licence check.** For Kokoro, YarnGPT, Piper and 9jaLingo TTS, read the model card and code licence. Record each in `report.md`. Drop any that forbids commercial or company use.
- [ ] **Step 2: Install surviving candidates** in a separate venv `spikes/voice/.venv` (never the main env).
- [ ] **Step 3: Run the six test lines** through each candidate (English candidates on `en`, Pidgin candidates on `pcm`):
  - en: "Good morning, drivers." / "Today's lesson is short." / "Watch the orange truck."
  - pcm: "Good morning, my drivers." / "Today lesson no long." / "Make una watch the orange truck."
  Save `spikes/voice/out/<engine>_<lang>_<n>.wav`. For each, record the real-time factor (synthesis seconds / audio seconds) and peak RAM.
- [ ] **Step 4: Write `report.md`** as a table: engine, language, licence, real-time factor, peak RAM, and file links. Mark any candidate slower than 10x real time as dropped.
- [ ] **Step 5: Samuel listens and picks** one engine and speaker per language, or `recorded` for Pidgin. Write his choice and the date in `DECISION.md`.
- [ ] **Step 6: Stage** `git add spikes/voice/report.md spikes/voice/DECISION.md` (not the wavs or the venv; add `spikes/voice/out/` and `.venv/` to `.gitignore`).

### Task 2: Package skeleton, style file, errors

**Files:**
- Create: `pyproject.toml`, `.gitignore`, `engine/vidkit/__init__.py`, `engine/vidkit/errors.py`, `engine/vidkit/style.py`, `engine/vidkit/tools.py`, `engine/vidkit/cli.py`
- Create: `tests/conftest.py`, `tests/fixtures/test_format/style.toml`, `tests/test_style.py`, `tests/test_tools.py`

**Interfaces:**
- Produces:
  - `class VidkitError(Exception)`: its message is the plain sentence shown to the user.
  - `@dataclass(frozen=True) class Style`: `name: str, width: int, height: int, fps: int, draft_width: int, draft_height: int, colours: dict[str, str], font_path: Path, caption_max_words: dict[str, int], tag_max_words: dict[str, int], max_captions: int, max_tags: int, max_highlights: int, length_min: float, length_max: float, length_cap: float, line_gap: float, voice: dict[str, dict[str, str]], music_path: Path | None, music_volume_db: float`
  - `load_style(format_dir: Path) -> Style` (reads `format_dir/style.toml` with `tomllib`; `font_path` and `music_path` are relative to `format_dir`; `music_path` defaults to `None`)
  - `require_tool(name: str) -> Path` (looks up the tool on PATH)
  - CLI entry point `vidkit = "vidkit.cli:main"` with argparse subcommands added by later tasks; `main(argv: list[str] | None = None) -> int` catches `VidkitError`, prints its message to stderr and returns 1.

- [ ] **Step 1: Write failing tests**

```python
def test_load_style_reads_limits(test_format_dir):
    s = load_style(test_format_dir)
    assert (s.width, s.height, s.fps) == (1920, 1080, 30)
    assert (s.draft_width, s.draft_height) == (1280, 720)
    assert s.caption_max_words == {"en": 7, "pcm": 9}
    assert s.tag_max_words == {"en": 3, "pcm": 4}
    assert (s.max_captions, s.max_tags, s.max_highlights) == (1, 2, 1)
    assert (s.length_min, s.length_max, s.length_cap) == (60, 120, 180)
    assert s.line_gap == 0.3
    assert s.music_path is None
    assert s.font_path.is_absolute()

def test_load_style_missing_file_is_plain_error(tmp_path):
    with pytest.raises(VidkitError, match="style.toml"):
        load_style(tmp_path)

def test_require_tool_missing_ffmpeg_says_how_to_install(monkeypatch):
    monkeypatch.setattr(shutil, "which", lambda n: None)
    with pytest.raises(VidkitError, match="winget install Gyan.FFmpeg"):
        require_tool("ffmpeg")

def test_cli_turns_vidkit_error_into_exit_1(capsys):
    # register a throwaway subcommand that raises VidkitError("boom")
    assert main(["_raise"]) == 1
    err = capsys.readouterr().err
    assert "boom" in err and "Traceback" not in err
```

- [ ] **Step 2: Run** `pytest tests/test_style.py tests/test_tools.py -v`. Expected: FAIL (module not found).
- [ ] **Step 3: Implement** the files above. `pyproject.toml`: package dir `engine`, Python `>=3.12,<3.13`, dependencies pinned to the exact current releases of `manim`, `pyyaml`, `pillow`, `numpy`; dev extra `pytest`; marker `slow`. Install-hint map in `tools.py`: `ffmpeg` and `ffprobe` -> `"winget install Gyan.FFmpeg"`.
- [ ] **Step 4: Run** `pip install -e .[dev]` then the tests. Expected: PASS.
- [ ] **Step 5: Stage** all files above.

### Task 3: Script file and the Pidgin gate

**Files:**
- Create: `engine/vidkit/script.py`, `tests/test_script.py`, `tests/fixtures/lesson_ok/script.md`

**Interfaces:**
- Produces:
  - `@dataclass(frozen=True) class Line: id: str, en: str, pcm: str, source: str`
  - `@dataclass(frozen=True) class Script: lesson: str, title: str, pcm_approved_by: str | None, lines: list[Line]`
  - `load_script(path: Path) -> Script`
  - `assert_pcm_final_allowed(script: Script) -> None` (raises `VidkitError` when `pcm_approved_by` is empty)

`script.md` format (exact):

```markdown
---
lesson: joining-the-expressway
title: Joining the expressway safely
pcm_approved_by:
---
## hook
en: Stopping at the end of the slip road is dangerous.
pcm: To stop for end of slip road dey dangerous.
source: key point 1
```

- [ ] **Step 1: Write failing tests:**
  - the fixture parses to 1+ lines with all fields;
  - a line missing `pcm:` raises `VidkitError` naming the line id;
  - duplicate line ids raise;
  - an empty `pcm_approved_by` parses to `None`, and `assert_pcm_final_allowed` raises with "Pidgin speaker";
  - a filled name passes;
  - a UTF-8 file with `₦` round-trips.
- [ ] **Step 2: Run** `pytest tests/test_script.py -v`. Expected: FAIL.
- [ ] **Step 3: Implement** with front matter via `yaml.safe_load` and line blocks split on `^## `.
- [ ] **Step 4: Run** the tests. Expected: PASS.
- [ ] **Step 5: Stage.**

### Task 4: Scene list, kit contract and checker

**Files:**
- Create: `engine/vidkit/scene.py`, `engine/vidkit/kit.py`, `engine/vidkit/checker.py`, `tests/fixtures/test_format/kit.py`, `tests/fixtures/lesson_ok/scene.yaml`, `tests/test_checker.py`
- Modify: `engine/vidkit/cli.py` (add `check`)

**Interfaces:**
- Consumes: `Style`, `Script`, `VidkitError`.
- Produces:
  - `@dataclass class VehicleSpec: id: str, type: str, colour: str, start: str, lane: int | None`
  - `@dataclass class TrafficSpec: density: str, speed_kmh: float, seed: int` (`density` in `{"light","medium","heavy"}`)
  - `@dataclass class Beat: line: str, at: float, actions: list[dict], caption: dict[str,str] | None, tags: list[dict], highlight: str | None, extras: list[dict]` (`tag:` in YAML may be one dict or a list; `extras` holds `arrow`, `gap_bracket`, `speed_tag`, `tick`, `cross`)
  - `@dataclass class Scene: title: str, format: str, layout: str, lanes: int, vehicles: list[VehicleSpec], traffic: TrafficSpec | None, beats: list[Beat]`
  - `load_scene(path: Path) -> Scene`
  - `class Kit(Protocol)`: `layouts: dict[str, Layout]`, `vehicle_types: dict[str, float]` (type -> length in metres), `actions: set[str]`, `extras: set[str]`. `class Layout(Protocol)`: `lane_counts: set[int]`, `starts: set[str]`, `highlights: dict[str, tuple[float,float,float,float]]`, `lane_paths(lanes: int) -> dict[str, Path2D]`, `draw(style: Style, lanes: int) -> Mobject`. `Path2D` is defined in Task 7; the Task 4 test kit leaves `lane_paths` and `draw` raising `NotImplementedError` until Tasks 7 and 8 fill them in.
  - `load_kit(format_dir: Path) -> Kit` imports `format_dir/kit/__init__.py` or `format_dir/kit.py` and returns its `KIT`.
  - `@dataclass(frozen=True) class Problem: where: str, message: str`
  - `check_scene(scene: Scene, script: Script, style: Style, kit: Kit) -> list[Problem]` (static rules; the length rule lives in Task 5)
  - CLI: `vidkit check <lesson_dir> --format <format_dir>` prints each problem as `<where>: <message>` and exits 1 if there are any.

- [ ] **Step 1: Write failing tests**, one pass case plus one fail case per rule, asserting the `where` and a key phrase:
  - unknown layout, vehicle type, action, highlight or extra;
  - zero or two hero vehicles (`id: hero`);
  - a start not in the layout's `starts`, or lanes not in `lane_counts`;
  - a `line:` not in the script;
  - a caption or tag missing `en` or `pcm`;
  - word limits: a caption of 8 en words fails and 7 passes; 10 pcm words fails and 9 passes; a tag of 4 en words fails;
  - three tags in one beat fails (`max_tags` 2).
- [ ] **Step 2: Run** `pytest tests/test_checker.py -v`. Expected: FAIL.
- [ ] **Step 3: Implement.** Words are counted with `len(text.split())`. The test kit fixture has one layout `straight` (lanes 2 to 4, start `left_edge`, highlight `middle`), vehicle `car` (4.5), and all spec actions (`cruise`, `follow`, `brake`, `stop`, `change_lane`, `merge`, `exit`).
- [ ] **Step 4: Run** the tests. Expected: PASS.
- [ ] **Step 5: Stage.**

### Task 5: Timeline, beat times, subtitles, length check

**Files:**
- Create: `engine/vidkit/timing.py`, `engine/vidkit/subtitles.py`, `tests/test_timing.py`

**Interfaces:**
- Consumes: `Script`, `Beat`, `Style`, `Problem`.
- Produces:
  - `@dataclass(frozen=True) class LineTime: id: str, start: float, end: float, wav: Path`
  - `@dataclass(frozen=True) class Timeline: lang: str, lines: list[LineTime], total: float`
  - `build_timeline(lang: str, line_ids: list[str], wavs: dict[str, Path], durations: dict[str, float], gap: float, lead_in: float = 0.5, tail: float = 1.0) -> Timeline`
  - `beat_start(timeline: Timeline, beat: Beat) -> float` (line start + `beat.at`)
  - `check_length(timeline: Timeline, style: Style) -> list[Problem]`
  - `write_srt(timeline: Timeline, script: Script, path: Path) -> None` (one cue per line, text in `timeline.lang`)

- [ ] **Step 1: Write failing tests:**
  - lines of 2.0 s and 3.0 s with gap 0.3 and lead_in 0.5 start at 0.5 and 2.8; total = 2.8 + 3.0 + 1.0;
  - `beat_start` adds `at`;
  - the SRT has cue `1` with timestamps `00:00:00,500 --> 00:00:02,500` and UTF-8 Pidgin text;
  - Review Focus 5: an en timeline at 90 s passes; a pcm timeline at 130 s returns a Problem whose `where` is `pcm` and whose message contains "130" and "120"; a timeline over 180 s says "hard cap".
- [ ] **Step 2: Run** `pytest tests/test_timing.py -v`. Expected: FAIL.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run** the tests. Expected: PASS.
- [ ] **Step 5: Stage.**

### Task 6: Voice layer

**Files:**
- Create: `engine/vidkit/voice/__init__.py`, `engine/vidkit/voice/base.py`, `engine/vidkit/voice/recorded.py`, `engine/vidkit/voice/<engine>.py` (one per engine in `spikes/voice/DECISION.md`), `engine/vidkit/voice/cache.py`, `engine/vidkit/pronounce.py`, `glossary/pronunciation.yaml`, `tests/test_voice.py`
- Modify: `engine/vidkit/cli.py` (add `voice`)

**Interfaces:**
- Consumes: `Style.voice`, `Script`, `build_timeline`.
- Produces:
  - `class VoiceEngine(Protocol): name: str; def synthesize(self, text: str, lang: str, speaker: str, out: Path) -> None`
  - `get_engine(name: str, lesson_dir: Path) -> VoiceEngine` (registry; an unknown name raises `VidkitError`)
  - `register_engine(name: str, factory: Callable[[Path], VoiceEngine]) -> None` (used by tests for the fake engine)
  - `apply_pronunciation(text: str, lang: str, table: dict) -> str` (whole-word replacements from `pronunciation.yaml`, per language)
  - `voice_lesson(lesson_dir: Path, script: Script, style: Style, lang: str) -> Timeline` (cache dir `lesson_dir/.voice_cache/`, key = sha256 of engine + speaker + final text; wav duration via the stdlib `wave` module)
  - `RecordedEngine`: reads `lesson_dir/<lang>/<line-id>.wav`. When any are missing, it raises `VidkitError` listing every missing file and its line text.
  - CLI: `vidkit voice <lesson_dir> --format <format_dir> [--lang en|pcm|both]`

`pronunciation.yaml` starts with `en: {FRSC: "F R S C", "km/h": "kilometres per hour"}` and the same entries for `pcm`.

- [ ] **Step 1: Write failing tests** with a `FakeEngine` registered in the test. It writes a sine wav of `len(text)*0.05` s and counts calls:
  - `voice_lesson` returns a Timeline whose line durations match the wavs;
  - running it twice calls the engine 0 times the second time; editing one line calls it exactly once;
  - pronunciation turns "FRSC says 50 km/h" into "F R S C says 50 kilometres per hour";
  - `RecordedEngine` with 1 of 3 files present raises listing the 2 missing paths;
  - Review Focus 3: each real engine adapter, pointed at a missing model folder, raises `VidkitError` containing "setup.ps1".
- [ ] **Step 2: Run** `pytest tests/test_voice.py -v`. Expected: FAIL.
- [ ] **Step 3: Implement**, including the adapters for the engines in `DECISION.md` (model folder `%LOCALAPPDATA%\vidkit\models\<engine>`).
- [ ] **Step 4: Run** the tests, then voice the fixture lesson with each real engine: `vidkit voice tests/fixtures/lesson_ok --format tests/fixtures/test_format --lang both`. Expected: PASS, plus wavs that play.
- [ ] **Step 5: Stage.**

### Task 7: Movement simulation

**Files:**
- Create: `engine/vidkit/geometry.py`, `engine/vidkit/motion.py`, `tests/test_motion.py`
- Modify: `tests/fixtures/test_format/kit.py` (fill `lane_paths`)

**Interfaces:**
- Consumes: `Scene`, `Kit`, `beat_start`, `Timeline`.
- Produces:
  - `class Path2D` (in `geometry.py`): built from a list of `(x, y)` points in metres; `length: float`, `point_at(s: float) -> tuple[float, float]`, `heading_at(s: float) -> float` (polyline with arc-length lookup)
  - `@dataclass class Trajectories: fps: int, positions: dict[str, np.ndarray]` (shape `(frames, 3)`: x, y, heading)
  - `simulate(scene: Scene, kit: Kit, timeline: Timeline, fps: int) -> Trajectories`

Rules:
- Fixed step of `1/fps`.
- Following uses the Intelligent Driver Model with these constants (metres, seconds): desired speed from `speed_kmh`, time headway 1.5, minimum gap 2.0, max accel 1.0, comfortable decel 2.0, exponent 4.
- Vehicle lengths come from `kit.vehicle_types`: car 4.5, rigid truck 9, articulated 16.5, danfo 6, okada 2, keke 3.
- Background traffic is spawned from `TrafficSpec` with `random.Random(seed)`: light 60 m spacing, medium 35 m, heavy 22 m.
- Actions start at their beat start.
- `merge` accepts a gap only when IDM safe braking holds for the follower in the target lane. Otherwise the vehicle waits at the end of its path.

- [ ] **Step 1: Write failing tests** on the test kit's straight layout:
  - the same scene and timeline give identical arrays (`np.array_equal`);
  - a different `seed` gives different traffic;
  - when the hero brakes to a stop in lane 1, the three followers reach their minimum speed in order (follower 1 first);
  - Review Focus 4: with heavy traffic and no gap, a `merge` hero waits; across all frames, no two vehicles in the same lane are closer than their summed half-lengths;
  - all traffic moves in +x (keep right: on a left-to-right road the travel lanes are the lower half of the frame).
- [ ] **Step 2: Run** `pytest tests/test_motion.py -v`. Expected: FAIL.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run** the tests. Expected: PASS.
- [ ] **Step 5: Stage.**

### Task 8: Renderer, shared callouts, mux, frames, render command

**Files:**
- Create: `engine/vidkit/callouts.py`, `engine/vidkit/render.py`, `engine/vidkit/mux.py`, `engine/vidkit/frames.py`, `engine/vidkit/report.py`, `tests/test_render.py`, `tests/fixtures/lesson_short/` (6-second lesson)
- Modify: `engine/vidkit/cli.py` (add `render`, `frames`), `tests/fixtures/test_format/kit.py` (fill `draw`)

**Interfaces:**
- Consumes: everything above.
- Produces:
  - Callouts, each taking `style: Style` and returning a Manim `VGroup`: `caption_card(text: str, style)`, `pointer_tag(text: str, target: tuple[float,float], style)`, `highlight_box(rect: tuple[float,float,float,float], style)` (dashed), `arrow(start, end, style)`, `gap_bracket(a, b, label: str, style)`, `speed_tag(kmh: int, target, style)`, `tick(target, style)`, `cross(target, style)`. All text uses Manim `Text` with the font family from `style.font_path` and **no markup parsing**.
  - `render_lesson(lesson_dir: Path, format_dir: Path, langs: list[str], draft: bool, out_root: Path) -> list[Path]`, in this order:
    1. Load style, script, scene and kit.
    2. Run the checker. On failure, write `check-report.md` and raise.
    3. For each lang: Pidgin gate (skipped for draft), voice, length check, simulate, Manim render (silent), mux, srt.
    Each language is independent: a length failure in `pcm` does not stop `en`. All problems go into `check-report.md`.
  - `mux(video: Path, timeline: Timeline, style: Style, out: Path) -> None`: ffmpeg concat of the line wavs with silences, `loudnorm=I=-16`, H.264 + AAC, args as a list. When `style.music_path` is set, it mixes the music in at `style.music_volume_db` under the voice.
  - `contact_sheet(video: Path, out: Path, every_s: float = 2.0) -> Path`
  - CLI: `vidkit render <lesson_dir> --format <format_dir> [--lang en|pcm|both] [--draft] [--out videos]`; `vidkit frames <video> [--every 2]`

Draft: 1280x720, a "DRAFT" label at top right, file `<lang>.draft.mp4`. Final: style size, `<lang>.mp4`. Outputs go to `out_root/<script.lesson>/`, with `script.md` and `scene.yaml` copied in.

- [ ] **Step 1: Write failing tests** (render tests marked `@pytest.mark.slow`) using the test format and `lesson_short` with the `FakeEngine`:
  - a draft render of `en` produces `en.draft.mp4`, which ffprobe reports as 1280x720 at 30 fps with an audio stream and a duration within 0.2 s of `timeline.total`;
  - a final `pcm` render with empty `pcm_approved_by` raises "Pidgin speaker" and writes no `pcm.mp4`;
  - a failing checker writes `check-report.md` listing the problems and renders nothing;
  - `en.srt`, `frames.png` and the copied `scene.yaml` exist;
  - with `music_path` set, the ffmpeg command built by `mux` has two audio inputs (unit test on the argument list, not slow);
  - Review Focus 1: a caption `"Pay ₦500 & don't <stop>"` renders without error;
  - Review Focus 2: the lesson and output live under `tmp_path / "with space"` and render fine;
  - Review Focus 5 (end to end): a lesson whose pcm timeline exceeds 120 s still produces `en.draft.mp4`, and `check-report.md` names `pcm`.
- [ ] **Step 2: Run** `pytest tests/test_render.py -v -m slow`. Expected: FAIL.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run** the full suite `pytest -v`. Expected: PASS. Open one `frames.png` and check the callouts are readable.
- [ ] **Step 5: Stage.**

### Task 9: Format maker tools and skill

**Files:**
- Create: `engine/vidkit/measure.py`, `engine/vidkit/golden.py`, `tests/test_measure.py`, `tests/test_golden.py`
- Create: `skills/video-format-maker/SKILL.md`, `skills/video-format-maker/templates/format-skeleton/` (`SKILL.md.tmpl`, `style.toml.tmpl`, `STYLE_GUIDE.md.tmpl`, `kit/__init__.py.tmpl`, `examples/sample.yaml.tmpl`), `formats/README.md`
- Modify: `engine/vidkit/cli.py` (add `measure`, `golden`)

**Interfaces:**
- Produces:
  - `measure(video: Path, out_dir: Path, scene_threshold: float = 0.3) -> dict`. It writes `frames/`, `sheet.png` and `measure.json` with keys `duration`, `width`, `height`, `cuts` (seconds) and `palette` (a list of `{"hex": "#rrggbb", "share": float}`, 8 colours, from Pillow `quantize(8)` over all sampled frames).
  - `side_by_side(ref_frames: list[Path], pilot_frames: list[Path], out: Path) -> Path`
  - `golden_save(format_dir: Path) -> None` (renders `examples/sample.yaml` as a draft and saves frames at 25/50/75% to `golden/`)
  - `golden_check(format_dir: Path, tolerance: float = 0.02) -> list[Problem]` (mean absolute pixel difference / 255, per frame)
  - CLI: `vidkit measure <video> --out <dir>`, `vidkit golden <format_dir> [--save]`

- [ ] **Step 1: Write failing tests.** Build a synthetic 6-second video with ffmpeg (`color=c=red` for 2 s, `blue` for 2 s, `green` for 2 s).
  - `measure` finds cuts near 2.0 and 4.0 (±0.1), and a palette containing colours within 10 of `#ff0000`, `#0000ff` and `#008000`.
  - Golden: an unchanged render passes; a style colour change fails and names the frame.
- [ ] **Step 2: Run** `pytest tests/test_measure.py tests/test_golden.py -v`. Expected: FAIL.
- [ ] **Step 3: Implement** the tools. Write `video-format-maker/SKILL.md` following spec section 7 steps 1 to 6 exactly. It must say:
  - the skill never downloads videos;
  - colours are measured, but positions, sizes and pacing are estimates;
  - at most 3 fix rounds;
  - a named person approves the look before `golden_save`;
  - it copies style only, never assets.
- [ ] **Step 4: Run** the tests. Expected: PASS.
- [ ] **Step 5: Stage.**

### Task 10: Driver format from the reel (straight road and slip road)

**Blocked until** Samuel saves the reel locally (spec section 11, item 1).

**Files:**
- Create: `formats/driver_training/style.toml`, `STYLE_GUIDE.md`, `kit/__init__.py`, `kit/roads.py`, `kit/vehicles.py`, `examples/sample.yaml`, `golden/`, `assets/fonts/<font>.ttf` + `OFL.txt`, `tests/test_driver_kit.py`

**Interfaces:**
- Consumes: the `Kit` contract (Task 4), `Path2D` (Task 7), callouts (Task 8), measure and golden tools (Task 9).
- Produces: `KIT` with:
  - layouts `straight_road` and `straight_road_with_slip_road` (slip road in `join` and `leave` variants), starts `left_edge` and `slip_road`, highlights `merge_zone` and `slip_road_end`;
  - all six vehicle types with the lengths from Task 7;
  - colour roles `hero` (orange) and `traffic_1..3`.

- [ ] **Step 1: Follow `video-format-maker/SKILL.md` on the reel file.** Run `vidkit measure` and write `STYLE_GUIDE.md` and `style.toml` (wide 1920x1080, keep right, voice block from `DECISION.md`). Pick the OFL font closest to the reel's rounded sans.
- [ ] **Step 2: Write kit tests** in `tests/test_driver_kit.py`: every layout's lane paths are continuous (no jump over 0.5 m between points) and keep right; `check_scene` passes `examples/sample.yaml`.
- [ ] **Step 3: Implement the kit** and the pilot render. Make the side-by-side sheet. Up to 3 fix rounds.
- [ ] **Step 4: Samuel approves the look.** Record his name and the date in `STYLE_GUIDE.md`, then run `vidkit golden formats/driver_training --save`.
- [ ] **Step 5: Run** `pytest -v`. Expected: PASS. **Stage.**

### Task 11: Remaining road pieces

**Files:**
- Modify: `formats/driver_training/kit/roads.py`, `kit/__init__.py`, `tests/test_driver_kit.py`
- Create: `formats/driver_training/examples/{t_junction,crossroads,roundabout,lay_by}.yaml`

**Interfaces:**
- Produces: layouts `t_junction`, `crossroads`, `roundabout` (anticlockwise circulation, as for right-hand traffic) and `lay_by`, each with its `starts`, `highlights` and lane paths.

- [ ] **Step 1: Write failing tests:**
  - each layout's paths are continuous;
  - roundabout paths circulate anticlockwise (signed area > 0);
  - each example passes `check_scene`;
  - simulating each example never puts two vehicles in the same lane closer than their summed half-lengths (the Task 7 invariant).
- [ ] **Step 2: Run** `pytest tests/test_driver_kit.py -v`. Expected: FAIL.
- [ ] **Step 3: Implement**, then render each example as a draft and look at the frames.
- [ ] **Step 4: Run** `pytest -v` and `vidkit golden formats/driver_training`. Expected: PASS. After Samuel's OK on the new layouts, add their golden frames.
- [ ] **Step 5: Stage.**

### Task 12: Driver training skill, lesson template, glossary

**Files:**
- Create: `engine/vidkit/glossary.py`, `tests/test_glossary.py`, `skills/driver-training-video/SKILL.md`, `skills/driver-training-video/templates/lesson-content.md`, `glossary/pidgin-terms.yaml`

**Interfaces:**
- Consumes: `vidkit check`, `vidkit voice`, `vidkit render`, `vidkit frames`.
- Produces:
  - `load_glossary(path: Path) -> dict[str, dict]` for entries shaped `{term: "slip road", pcm: "...", status: approved|proposed, approved_by: str|null}`;
  - the skill the colleague calls.

- [ ] **Step 1: Write failing tests** for `load_glossary`: duplicate terms raise; `status` must be `approved` or `proposed`; an `approved` entry needs `approved_by`; an empty file returns `{}`.
- [ ] **Step 2: Run** `pytest tests/test_glossary.py -v`. Expected: FAIL.
- [ ] **Step 3: Implement** `glossary.py`.
- [ ] **Step 4: Run** the tests. Expected: PASS.
- [ ] **Step 5: Write `SKILL.md`** following spec section 6.3 steps 1 to 6 exactly, with these hard rules:
  - never use facts outside `lesson-content.md`;
  - list each line's `source` in `script.md`;
  - stop for Pidgin approval;
  - never hand-edit rendered output;
  - report the output folder and the lengths.
  The template has the spec's fields: topic, audience, the FRSC rule and where it's quoted from, key points, common mistakes, what the driver must do, Pidgin terms, and reviewer name. The glossary starts empty; terms are added only through lessons.
- [ ] **Step 6: Stage.**

### Task 13: Setup scripts, guide and licences

**Files:**
- Create: `setup.ps1`, `test.ps1`, `SETUP_GUIDE.md`, `TROUBLESHOOTING.md`, `README.md`, `THIRD_PARTY_LICENCES.md`, `tests/fixtures/smoke_lesson/` (10-second lesson, `pcm_approved_by: smoke test`)

**Interfaces:**
- `setup.ps1`:
  - checks for Python 3.12 and ffmpeg (if one is missing, prints the winget line and stops);
  - creates `.venv` and runs `pip install -e .`;
  - downloads the voice models from `DECISION.md` to `%LOCALAPPDATA%\vidkit\models\`;
  - copies `skills\*` to `%USERPROFILE%\.claude\skills\`;
  - is safe to run twice.
- `test.ps1`: renders `smoke_lesson` in both languages (final, not draft) into `videos\_smoke\`, checks both files with ffprobe, prints `PASS` or one plain reason, and exits 0 or 1.

- [ ] **Step 1: Write the scripts and docs.** The guide's steps follow spec section 8 word for word. `TROUBLESHOOTING.md` covers: ffmpeg not found, wrong Python version, model download failed, `pcm` blocked by the approval gate, checker failures, and slow renders (use `--draft`).
- [ ] **Step 2: Fresh install test.** Copy the repo (without `.venv`) to `%TEMP%\dvk test\`, a path with a space. Follow `SETUP_GUIDE.md` literally. Expected: `test.ps1` prints `PASS`. Fix anything the guide got wrong.
- [ ] **Step 3: Licence audit.** Every font, model and pinned package is listed in `THIRD_PARTY_LICENCES.md` with its licence, and none forbids company use.
- [ ] **Step 4: Stage.**

### Task 14: Real lessons and handover package

**Blocked until** Samuel sends 2 or 3 real lesson contents and names a Pidgin reviewer.

- [ ] **Step 1:** For each lesson, run the `driver-training-video` skill end to end as the colleague would, starting from their `lesson-content.md`.
- [ ] **Step 2:** The Pidgin reviewer approves each script. Render finals in both languages.
- [ ] **Step 3:** Put all the `frames.png` sheets side by side and check consistency: colours, caption position, font and pacing. Fix problems in the kit, never per video. Re-run `vidkit golden`.
- [ ] **Step 4:** Run the full `pytest -v` suite. Expected: PASS.
- [ ] **Step 5:** Build `driver-video-kit-<date>.zip` without `.venv`, `.voice_cache`, `spikes/voice/out` or `videos/_smoke`. Stage the lesson sources. Delivery by zip or private repo is Samuel's choice.
