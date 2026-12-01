---
name: video-format-maker
description: Use when someone wants a new video format for vidkit (a repeatable look for a family of videos) made from a reference video they saved on their PC. It measures the reference, builds the format folder, tests a pilot, and writes the new format's own skill. Style only, never assets.
---

# Video format maker

A format is a folder `formats/<name>/` with `style.toml`, `kit/` (building blocks), `STYLE_GUIDE.md`,
`examples/sample/` and `golden/`. This skill makes one from a reference video, then writes a small skill
for that format so later videos look the same every time.

Run every command from the repo root as `vidkit ...`. It runs inside the kit's `.venv` (activate it first with
`.venv\Scripts\activate`, or the setup script has already done it).

## Rules (do not break these)

- **Never download a video.** The user saves the reference file on their PC and gives you the path. If they
  only have a link, ask them to save the file first.
- **Colours are measured. Positions, sizes and pacing are estimates.** Say so in `STYLE_GUIDE.md`. Mark every
  estimate with the word "estimate".
- **Style only, never assets.** Copy the look: colours, layout, text size, pacing. Never copy logos,
  footage, music, voices, fonts that are not free to use, or any picture from the reference.
- **At most 3 fix rounds** on the pilot (step 4). If it is still off, show the user what is left and ask.
- **A named person approves the look** before you run `vidkit golden ... --save`. Not you. Record their name
  and the date in `STYLE_GUIDE.md`.
- Plain English, short sentences, no em dashes in anything you write for the user.

## Step 1. Ask

Ask these, one message, short answers are fine:

1. What is the purpose of the videos, and who watches them?
2. Wide (16:9) or vertical (9:16)?
3. Which languages? (The driver app uses English and Nigerian Pidgin.)
4. Voice or no voice?
5. Target length in seconds (minimum, maximum).
6. Where is the reference video saved? (A file path.)

Pick a short lowercase name for the format, for example `driver_training`.

Then copy the whole `skills/video-format-maker/templates/format-skeleton/` folder to `formats/<name>/`, drop
the `.tmpl` endings, and fill every `{{...}}` placeholder. (`SKILL.md.tmpl` is for step 6, so move it out of
the format folder when you copy.) The placeholders:

| Placeholder | What goes there |
|---|---|
| `{{name}}` | the format's short name |
| `{{title}}` | a readable title |
| `{{purpose}}` | what the videos are for |
| `{{audience}}` | who watches |
| `{{shape}}` | wide (16:9) or vertical (9:16) |
| `{{languages}}` | for example "English and Nigerian Pidgin" |
| `{{width}}`, `{{height}}` | final size in pixels |
| `{{draft_width}}`, `{{draft_height}}` | draft size in pixels (about two thirds) |
| `{{colour_road}}`, `{{colour_hero}}`, `{{colour_text}}` | measured hex colours, like `#3A3F47` |
| `{{font_file}}` | file name of the free font in `fonts/` |
| `{{length_min}}`, `{{length_max}}`, `{{length_cap}}` | seconds: target range and hard stop |
| `{{voice_engine_en}}`, `{{voice_engine_pcm}}` | `silent` while building (see step 4) |
| `{{layout}}` | name of a layout you wrote in the kit (step 3) |
| `{{sample_line_en}}`, `{{sample_line_pcm}}` | one line of script for the sample |
| `{{sample_caption_en}}`, `{{sample_caption_pcm}}` | the caption shown for that line |

## Step 2. Study the reference

```
vidkit measure "<path to reference.mp4>" --out formats/<name>/study
```

This writes `formats/<name>/study/frames/` (named by time, for example `t_0012.00.png` and
`t_0012.40_cut.png`), `sheet.png` and `measure.json` (duration, size, cut times, the
8 main colours as hex). Look at `sheet.png` and the frames. Then write:

- `formats/<name>/STYLE_GUIDE.md` from the template: what you saw. Colours come from `measure.json`.
  Positions, text sizes, pacing and caption timing are estimates from the frames. Say so.
- `formats/<name>/style.toml` from the template: the fixed values. Use the measured hex colours.
  Pick a font that is free to use and put the font file and its licence in the format's `fonts/` folder.

## Step 3. List the building blocks

From the frames, list what the format needs to draw (roads, vehicles, labels, boxes). Reuse the engine's
callouts (captions, tags, highlights, arrows, brackets). Write only the new blocks in `formats/<name>/kit/`.
The kit must expose `KIT` with `layouts`, `vehicle_types`, `actions` and `extras`. Use the test format in
`tests/fixtures/test_format/` as the model.

The sample cannot render until you have written at least one layout in the kit. The skeleton kit has none.

## Step 4. Pilot and compare

0. While building and piloting, keep the voice engine at `silent` (speaker `default`) for both English and
   Pidgin in the new format's `style.toml`. That gives repeatable timing and needs no voice software.
1. Finish the sample lesson in `formats/<name>/examples/sample/` (`script.md` and `scene.yaml`, with
   `pcm_approved_by: format sample` in the script header). Use the layout you wrote in step 3.
2. Render a draft: `vidkit render formats/<name>/examples/sample --format formats/<name> --lang en --draft --out formats/<name>/study/pilot`
   (A draft skips only the minimum-length rule, so a short sample is fine.)
3. Measure the pilot: `vidkit measure formats/<name>/study/pilot/<lesson>/en.draft.mp4 --out formats/<name>/study/pilot-measure`
4. Compare: `vidkit compare formats/<name>/study/frames formats/<name>/study/pilot-measure/frames --out formats/<name>/study/side-by-side.png`
5. Look at the sheet. Check colours, layout, text size, pacing and readability. Fix what is off.

Repeat up to 3 times. Tell the user each round what you changed.

## Step 5. A person approves

Show `formats/<name>/study/side-by-side.png` to the user. Ask a named person to approve the look. When they say yes:

1. Write their name and the date under "Approval" in `STYLE_GUIDE.md`.
2. Save the key frames: `vidkit golden formats/<name> --save`
3. Check it: `vidkit golden formats/<name>` must print "Golden frames match."
4. Only now switch the voices in `style.toml`: English to `piper` with speaker `en_US-ljspeech-high`, Pidgin to
   `recorded`. (Golden frames always render with the silent voice, so they stay valid.)

Without a yes from a named person, do not run `--save`.

## Step 6. Write the format skill and install it

1. Make `skills/<name>-video/` from `skills/video-format-maker/templates/format-skeleton/SKILL.md.tmpl`.
   Replace every `{{placeholder}}`. Keep it short.
2. Copy that folder into `%USERPROFILE%\.claude\skills\<name>-video\` so Claude Code finds it. (The setup
   script does this copy later for the colleague's PC.)
3. Add one line to `formats/README.md` under "Formats": the name, what it is for, the date.
4. Tell the user what was made and where, and what they should do next.

## Templates

Folder: `skills/video-format-maker/templates/format-skeleton/`. Files with `.tmpl` are copied without the
`.tmpl` ending. `{{name}}`, `{{title}}`, `{{purpose}}` and similar are placeholders you fill in.
