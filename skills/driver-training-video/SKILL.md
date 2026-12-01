---
name: driver-training-video
description: Use when someone wants a driver training video (Nigeria, FRSC Highway Code) made from lesson content they supply. It turns lesson-content.md into a script, a Pidgin review step, a scene list, and final English and Nigerian Pidgin videos with vidkit.
---

# Driver training video

You make a short top-down animated video that teaches one driving rule. It comes out twice: English (`en`) and
Nigerian Pidgin (`pcm`). The person gives you the lesson content. You turn it into a script and a scene list.
The `vidkit` tool draws and voices the video.

Run every command from the repo root as `vidkit ...`. It runs inside the kit's `.venv` (activate it first with
`.venv\Scripts\activate`, or the setup script has already done it).

Folders, with `<slug>` as the lesson's short name:

- `lessons/<slug>/` holds `lesson-content.md`, `script.md`, `scene.yaml` and the Pidgin recordings `pcm/<line-id>.wav`.
- `videos/<slug>/` holds the results. Always render with `--out videos`.
- `formats/driver_training/` is the look and the kit of building blocks. Never change it.
- `glossary/pidgin-terms.yaml` is the list of agreed Pidgin terms.

## Hard rules (do not break these)

- **Use only the facts in `lesson-content.md`.** No web search. No road rules from your own memory. Never
  invent an FRSC rule, a number, a distance or a speed. If the content does not say it, the video does not say it.
- **Every script line has a `source:`** that names the part of `lesson-content.md` it comes from.
- **Never skip the Pidgin approval.** Stop at step 3 until a Pidgin speaker has approved. Do not write their
  name yourself.
- **Never edit rendered output** (videos, `frames.png`, subtitles). Fix the script or `scene.yaml`, then render again.
- **Keep text short.** Caption: at most 7 words in English, 9 in Pidgin. Tag: at most 3 in English, 4 in Pidgin.
  Script lines: about 15 words or fewer. Total video length 60 to 120 seconds.
- **Fix problems in the scene or script, never in the kit.** If the kit cannot show what the lesson needs,
  stop and tell a person. Do not work around it.
- Plain English, short sentences, no em dashes in anything you write for the user.

## Step 1. Read the lesson content

If the person has no `lesson-content.md` yet, copy `skills/driver-training-video/templates/lesson-content.md`
to `lessons/<slug>/lesson-content.md` and ask them to fill it in (ask for the slug first if you need a folder name).

Read it. The slug comes from its `slug` field: lowercase words joined by hyphens. If `slug` is empty, ask.
The lesson folder is `lessons/<slug>/`, and `lesson:` in `script.md` must equal that slug exactly, because the
output folder name `videos/<slug>/` comes from it.

Lines starting with `>` in the file are hints. A field that holds only a hint is empty. If a required field is
empty (everything except "Pidgin terms"), ask the person for it. Never use a hint's example as content. Do not
fill gaps yourself.

## Step 2. Write the script

Write `lessons/<slug>/script.md`. Exact format:

```
---
lesson: <slug>
title: <readable title>
pcm_approved_by:
---
## hook
en: Stopping at the end of the slip road is dangerous.
pcm: To stop for end of slip road dey dangerous.
source: key point 1

## rule
en: ...
pcm: ...
source: FRSC rule
```

- Leave `pcm_approved_by:` empty. Line ids are short and lowercase (`hook`, `rule`, `mistake`, `fix`, `recap`).
  Every id is used once. Every line has `en:`, `pcm:` and `source:`.
- Write the English first. Plain, short sentences. About 2.3 spoken words per second, so 60 to 120 seconds is
  roughly 140 to 275 words in all.
- Then write the Pidgin. Read `glossary/pidgin-terms.yaml` first and use every term listed there. Use the terms
  the person gave under "Pidgin terms". The Pidgin must say the same thing as the English. Do not add facts.
- For each new Pidgin term you had to choose, add an entry to `glossary/pidgin-terms.yaml` with
  `status: proposed` and `approved_by: null`.

## Step 3. Stop for the Pidgin speaker

Tell the person: the Pidgin speaker (the reviewer named in `lesson-content.md`) must read the Pidgin lines in
`script.md` and the proposed terms. Wait.

When they approve (and any fixes are made):

1. Write their name after `pcm_approved_by:` in `script.md`.
2. In `glossary/pidgin-terms.yaml`, change each approved term to `status: approved` and set `approved_by` to their name.

Do not go on to the final Pidgin video before this. Steps 4 and 5 can run while you wait, but nothing
final for Pidgin can.

## Step 4. Write the scene

First read the "Kit vocabulary" section of `formats/driver_training/STYLE_GUIDE.md` and the examples in
`formats/driver_training/examples/`. Use only the layouts, vehicle types, actions and extras listed there.
Never use one that is not listed.

Write `lessons/<slug>/scene.yaml` from the script and the examples. One scene list serves both languages.
Every beat has a `line:` that matches a script line id. Every caption and tag has both `en:` and `pcm:`
text. Exactly one hero vehicle. At most one caption, two tags and one highlight on screen at once.
Keep each beat to one idea, and keep traffic light unless the lesson is about busy traffic.

Two extras are for truck lessons: `blind_spots` (shaded zones around a truck) and `stopping_distance` (a bar
ahead of a vehicle). Both need `on:` (the vehicle id). The sizes of the blind spot zones are only an
illustration. `stopping_distance` needs `metres:` and a `label:`. The engine has no formula for it: take the
number from `lesson-content.md`. If the lesson content gives no number, do not use `stopping_distance`; ask
the colleague for the number instead of guessing.

Then check it:

```
vidkit check lessons/<slug> --format formats/driver_training
```

It prints plain reasons and exits non-zero until the scene is right. Fix `scene.yaml` or `script.md` and run it
again until it prints no problems. It also runs a quick movement check on estimated English and Pidgin line
times. Its findings start with `Warning:` and do not stop the check or the render (they are also written to
`check-report.md`). If a warning says a vehicle "Never finished merging" (or changing lane, or leaving by the
exit), the video would show the move cut off: give the move earlier in the script, slow the traffic, or allow
more time, unless the lesson means to show exactly that.

## Step 5. Draft render in English

```
vidkit render lessons/<slug> --format formats/driver_training --lang en --draft --out videos
```

A draft is small and carries a DRAFT mark. A draft skips only the 60 second minimum length. Final renders must
be 60 to 120 seconds. A Pidgin draft (`--lang pcm --draft`) also works before the Pidgin approval, marked DRAFT.

The render writes the contact sheet `videos/<slug>/frames.png`. Open it and look at it
against the rules in `formats/driver_training/STYLE_GUIDE.md`: one orange hero vehicle, traffic keeping right,
captions readable, nothing overlapping, the picture matching each line. If something is wrong, fix `scene.yaml`
(or the script), run `vidkit check` again, and render again. Never fix the video file itself.
(Optional: `vidkit frames videos/<slug>/en.draft.mp4` makes a denser sheet named `en.draft.frames.png`.)

## Step 6. Pidgin audio

Pidgin is voiced by a person. Run:

```
vidkit voice lessons/<slug> --format formats/driver_training --lang pcm
```

It lists every Pidgin line and the exact file name to record, like `lessons/<slug>/pcm/hook.wav`. Give the
list to the Pidgin speaker. They record one line per file: quiet room, one voice, mono wav. Put the files in
`lessons/<slug>/pcm/`. Run the same command again. It reports any missing or unusable file. Repeat until it
passes. When nothing is missing it just prints the line count and total seconds. That means every recording is
in place.

English needs no recording. `vidkit` voices it on this PC.

## Step 7. Final render and report

Both languages (this refuses to run Pidgin without the approval from step 3 and the recordings from step 6):

```
vidkit render lessons/<slug> --format formats/driver_training --lang both --out videos
```

Then report to the person:

- the output folder `videos/<slug>/` and its files: `en.mp4`, `pcm.mp4`, `en.srt`, `pcm.srt`, `frames.png`,
  `check-report.md`;
- the length of each video in seconds;
- anything a person must check. Always include: the Pidgin speaker should watch `pcm.mp4` once, and someone
  who knows the rule should confirm the pictures match the FRSC rule in `lesson-content.md`;
- any problem in `check-report.md`, and anything the kit could not show.

If one language fails, the other still renders. Fix the cause in the script or scene and render again.
