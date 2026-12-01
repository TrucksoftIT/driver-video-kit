# Driver video kit: design spec

- Date: 30 Nov 2026
- Owner: Samuel Sholarin (builds and hands over). End user: his colleague who works on the company's driver
  learning application.
- Status: design approved in conversation (sections 1 to 5); this written spec awaits Samuel's review.

## 1. Purpose and success

The company trains its drivers through a learning app. The colleague building that app needs short training
videos in one consistent house style, modelled on the @whatmakesitrun reel "Why slow merging can make highway
traffic brake" (instagram.com/reel/DfcPphjAZJu): a flat, top-down road with moving traffic, a white caption
card, small pointer tags, a dashed highlight box and a voiceover.

Samuel sends the colleague one folder containing:

1. `driver-training-video`: a Claude Code skill that turns lesson content into finished videos.
2. `video-format-maker`: a Claude Code skill that turns any reference video into a new format skill.
3. A Windows setup guide with a one-command install and a one-command test.

**Success means:** the colleague installs the folder by following the guide, fills in a lesson template, asks
Claude for a video, and gets an English and a Pidgin video in the house style with no hand fixes. Every video
looks and sounds like it belongs to the same series.

## 2. Decisions (all made by Samuel, 30 Nov 2026)

| Topic | Decision |
|---|---|
| Who uses it | The colleague, on Claude Code for Windows. Samuel only builds and sends it. |
| Scope | Both skills: format maker and driver skill. |
| Road rules | Nigeria: vehicles keep right; rules from the FRSC Highway Code. |
| Content | The colleague supplies the lesson content. The skill never researches or invents rules. |
| Screen | Wide 16:9, 1920x1080. |
| Languages | Every video is rendered in English (`en`) and Nigerian Pidgin (`pcm`); the app toggles between them. |
| Engine | Manim Community Edition (MIT licence). |
| Cost and place | Everything runs locally on the PC and is free: no cloud APIs, no paid licences, no keys. |
| Voice | Free local text-to-speech, picked by ear after a test (section 6.4). |

## 3. Not in version 1

- Putting videos into the app (that's the colleague's work).
- Road signs and traffic lights (version 2).
- Background music on by default (a free track can be switched on).
- Languages other than English and Pidgin. Vertical video.
- Any cloud service, AI-generated people, or cloned voices.
- Copying the reference creator's assets: footage, logos, characters, music or voice. Only the style is copied.

## 4. Architecture

One shared engine does the plumbing. Each format is a thin layer on top: a style file plus a kit of building
blocks plus a skill. The driver format is the first one.

```
driver-video-kit/
  README.md                 what this is, in five lines, plus links
  SETUP_GUIDE.md            Windows steps for the colleague
  TROUBLESHOOTING.md
  setup.ps1                 makes the Python environment, installs the engine, fetches voice models,
                            copies both skills into %USERPROFILE%\.claude\skills
  test.ps1                  renders a 10-second sample in en and pcm, prints PASS or the reason it failed
  engine/vidkit/            shared Python package (section 5)
  formats/driver_training/  style.toml, kit/, examples/, golden/ (section 6)
  skills/
    driver-training-video/  SKILL.md, templates/lesson-content.md
    video-format-maker/     SKILL.md, templates/format-skeleton/
  glossary/
    pidgin-terms.yaml       fixed Pidgin wording for road terms, grows per lesson
    pronunciation.yaml      how the voice must say abbreviations and units
  assets/fonts/             one bundled open-licence (OFL) font + its licence
  videos/                   output, one folder per lesson
  tests/                    pytest suite
  THIRD_PARTY_LICENCES.md   every bundled model, font and library, with its licence
  docs/specs, docs/plans
```

Code is built at `C:\Users\Trucksoft IT\Downloads\driver-video-kit` (outside OneDrive because the voice models
are several GB). Local git repo, nothing pushed. Delivered as a zip unless Samuel chooses a private repo.

## 5. Shared engine (`vidkit`)

Python 3.12, Manim Community Edition with the Cairo renderer, text through Pango (no LaTeX), ffmpeg for audio
and muxing. A command line `vidkit` with these commands:

| Command | Does |
|---|---|
| `vidkit check <scene.yaml>` | Runs the checker (5.3); exits non-zero with plain reasons. |
| `vidkit voice <lesson>` | Voices every script line in both languages; caches audio. |
| `vidkit render <lesson> [--lang en\|pcm\|both] [--draft]` | Check, voice, render, mux, subtitles, frame sheet, report. |
| `vidkit frames <video>` | Contact sheet of still frames (used for review and by the format maker). |
| `vidkit measure <reference.mp4>` | Format maker helper: frames at cuts and every second, main colours as hex, cut times. |
| `vidkit golden <format>` | Renders the format's fixed sample and compares key frames with the approved ones. |

### 5.1 Script (`script.md`)

- Written by Claude from the colleague's `lesson-content.md` only. Each line has an id (`hook`, `rule`,
  `mistake`, `fix`, `recap`...), the English text, the Pidgin text, and the content item it comes from.
- Plain, short sentences (target at most 15 words), about 2.3 words per second when spoken.
- Header field `pcm_approved_by:`. Until a Pidgin speaker fills it in, Pidgin renders only as `--draft`
  with a visible DRAFT mark, and the final Pidgin render refuses to run.

### 5.2 Scene list (`scene.yaml`)

The only thing Claude writes for the picture. One scene list serves both languages.

```yaml
title: Joining the expressway safely
format: driver_training
layout: straight_road_with_slip_road
lanes: 3
vehicles:
  - { id: hero, type: articulated_truck, colour: hero, start: slip_road }
  - { traffic: medium, speed_kmh: 80, seed: 7 }
beats:
  - line: hook
    actions: [{ vehicle: hero, do: stop }]
    tag: { on: hero, text: { en: "stopped", pcm: "don stop" } }
  - line: rule
    caption: { en: "Match the traffic speed", pcm: "Move as other motor dey move" }
    highlight: merge_zone
```

Beats are tied to script lines, not seconds. Each beat starts when its line starts, plus an optional `at`
offset in seconds. Line start times come from that language's voice (5.4), so the English and Pidgin videos
show the same scene, each timed to its own voice.

### 5.3 Checker

It runs before every render. Any failure stops the render with a plain reason. The limits live in the
format's `style.toml`. Driver defaults:

- Every block, layout, vehicle type and action exists in the format's kit.
- Exactly one hero vehicle.
- Vehicles start on valid road pieces and lanes.
- Every `line:` exists in `script.md`, and every script line has English and Pidgin text.
- Every caption and tag has both `en` and `pcm` text.
- Caption: at most 7 words in English, 9 in Pidgin. Tag: at most 3 in English, 4 in Pidgin.
- At most one caption, two tags and one highlight on screen at once.
- Total length 60 to 120 seconds (hard cap 180 seconds).

### 5.4 Voice

- One interface: `synthesize(text, lang) -> wav`. Engine and speaker per language are fixed in `style.toml`,
  so every video uses the same narrator.
- `pronunciation.yaml` is applied before synthesis.
- Every line is voiced separately. Its exact length gives the timing, so no speech-to-text is needed.
  The gap between lines is 0.3 s (style setting).
- Audio is cached by (engine, speaker, text), so a re-render reuses unchanged lines.
- Fallback engine `recorded`: prints the lines to record and the file names to use (`pcm/<line-id>.wav`).
  Timing then follows the recordings. It can be used per language.
- Final audio is loudness-normalised with ffmpeg (`loudnorm`, -16 LUFS).

### 5.5 Render and outputs

Manim renders 1920x1080 at 30 fps, once per language, from the same scene graph. ffmpeg muxes it with the
voice into H.264 MP4 with AAC audio. Output per lesson:

```
videos/<lesson-slug>/
  en.mp4  pcm.mp4  en.srt  pcm.srt
  script.md  scene.yaml  frames.png  check-report.md
```

File names are fixed so the app can pick `<slug>/<lang>.mp4`.

`--draft` renders at 1280x720 with a visible DRAFT mark, for quick previews and for unapproved Pidgin.
Draft files are named `en.draft.mp4` / `pcm.draft.mp4`, so they can never be mistaken for finals.

### 5.6 Movement

Fixed time step and seeded randomness, so the same input always gives identical frames. Vehicles follow
lane paths. Following uses a simple car-following model (the Intelligent Driver Model), so one late brake
spreads backwards through traffic as it does in the reel. Actions: `cruise`, `follow`, `brake`, `stop`,
`change_lane`, `merge` (into the nearest safe gap), `exit`.

## 6. Driver training format

### 6.1 Look (style file values are measured from the reference in the build, then approved)

- Top-down view. Road runs left to right across the wide frame. Traffic keeps right.
- Grey tarmac, white lane lines (dashed between lanes), green verges with round trees.
- One hero vehicle in orange. Other traffic in white, light grey and dark grey.
- White caption card with bold dark text, top left. White pointer tags with a thin line. Dashed highlight box.
- One bundled OFL font for all text.

### 6.2 Kit, version 1

- Road pieces: straight road (2 to 4 lanes), slip road (join and leave), T-junction, crossroads, roundabout,
  lay-by.
- Vehicles: car, rigid truck, articulated truck/tanker, bus (danfo), okada, keke.
- Callouts: caption card, pointer tag, dashed highlight box, arrow, gap bracket (shows a distance or seconds
  gap), speed tag, tick and cross marks, blind spot zones (shaded zones around a truck, illustrative sizes) and
  a stopping distance bar (exactly the metres given in the lesson content; no built-in formula).
- Changes after approval: Samuel approved the two truck teaching callouts above (blind spot zones, stopping
  distance bar) on 1 Dec 2026, after seeing the first pilot.

### 6.3 The skill's steps (`driver-training-video/SKILL.md`)

1. Read `lesson-content.md`. If a required field is empty, ask for it. Never fill gaps with outside facts.
2. Write `script.md` (English, then Pidgin using `pidgin-terms.yaml`). Add any new term to the glossary as
   `proposed`.
3. Stop for the Pidgin speaker to approve the Pidgin lines (and the proposed terms).
4. Write `scene.yaml`. Run `vidkit check` and fix until it passes.
5. Run `vidkit render --lang both`. Open `frames.png` and check it against the format's rules list.
6. Report the output folder, the lengths, and anything that needs a person to look at it.

`lesson-content.md` template fields: topic, audience, the FRSC rule and where it's quoted from, key points,
common mistakes, what the driver must do, Pidgin terms to use, and the reviewer's name.

### 6.4 Voice test (first build step)

Same 3 neutral English lines and 3 Pidgin lines (greetings and instructions, no road rules) through each
candidate, on Samuel's PC. The test records speed and memory use. Samuel picks by ear.

- English candidates: Kokoro, YarnGPT (Nigerian-accented English), Piper.
- Pidgin candidates: 9jaLingo TTS, and YarnGPT reading Pidgin text.
- A candidate is dropped if its licence doesn't allow company use, or if it can't run on CPU within 10x real
  time.
- If no Pidgin voice passes, Pidgin uses the `recorded` engine.

## 7. Format maker (`video-format-maker/SKILL.md`)

1. Ask: purpose, audience, wide or vertical, languages, voice or not, target length.
2. Study the reference video file the user saved locally (the skill never downloads). Run `vidkit measure`,
   look at the frames, and write `STYLE_GUIDE.md` (what it saw: colours measured; positions, sizes and pacing
   estimated from frames and marked as estimates) and `style.toml` (the fixed values).
3. List the building blocks the frames need. Reuse engine callouts and write only the new blocks.
4. Write one sample scene list and render a pilot. Build a side-by-side sheet of pilot and reference frames.
   Check colours, layout, text size, pacing and readability. Up to 3 fix rounds.
5. A person approves the look. Record the name and date in `STYLE_GUIDE.md`, and save the approved key frames
   to `golden/`.
6. Write the format skill from `templates/format-skeleton/` and install it into Claude Code. Add it to
   `formats/README.md`.

The driver format is produced by running these steps on the merging reel. That proves the maker before the
handover.

## 8. Setup (SETUP_GUIDE.md)

Needs Windows 10 or 11, Claude Code, about 10 GB free disk, and 8 GB RAM (16 GB recommended).

1. `winget install Python.Python.3.12` and `winget install Gyan.FFmpeg`.
2. Unzip to `C:\driver-video-kit`.
3. Run `setup.ps1`.
4. Run `test.ps1`, which must print PASS and leave two playable 10-second samples.
5. Copy the lesson template, fill it in, and ask Claude: "make a driver training video from this lesson".

## 9. Testing

- Unit tests (pytest): scene list parsing, every checker rule (pass and fail case), timing math, subtitle
  output, the pronunciation list, the Pidgin approval gate, and determinism (same input gives same vehicle
  positions).
- Golden test: `vidkit golden driver_training` matches approved key frames within a small pixel tolerance.
- End to end: 2 or 3 real lessons, rendered in both languages from content Samuel or the colleague provides,
  then reviewed side by side for consistency.
- Fresh install: follow SETUP_GUIDE.md in a clean folder on Samuel's PC. The colleague then runs `test.ps1`
  and sends the result before making real lessons.

## 10. Risks

| Risk | Plan |
|---|---|
| No local Pidgin voice sounds right | `recorded` engine; decided at the voice test. |
| Claude's Pidgin reads unnaturally | Human approval gate plus the shared glossary. |
| Slow renders on CPU | Measure in the build; draft mode renders at 720p for previews. |
| Manim install trouble on Windows | Pinned versions in `setup.ps1`, checked by the fresh-install test. |
| Model or font licence blocks company use | Licence check before anything is bundled; listed in THIRD_PARTY_LICENCES.md. |
| Roundabout and junction geometry take longer than expected | Build straight road and slip road first; the others follow in the same kit. |

## 11. Waiting on Samuel

1. A locally saved copy of the reference reel (the format maker's input).
2. The colleague's PC memory and graphics card.
3. A Pidgin speaker to approve scripts and glossary terms.
4. Two or three real lesson contents (the merging lesson can be one).
5. Zip or private GitHub repo for delivery.
