# Driver video kit

This kit makes short training videos for truck drivers, in English and Nigerian Pidgin.
You give it the lesson content. Claude Code turns it into a script and a top-down road animation.
Everything runs on your own PC. It is free and needs no internet after setup.
The English voice is made on the PC. The Pidgin voice is a person who records each line.

## What is in the folder

| Path | What it is |
|---|---|
| `setup.ps1` | One-time setup. Safe to run twice. |
| `test.ps1` | Makes a 10 second sample video in both languages. Must print PASS. |
| `SETUP_GUIDE.md` | Start here. Step by step, in plain English. |
| `TROUBLESHOOTING.md` | What to do when something goes wrong. |
| `THIRD_PARTY_LICENCES.md` | Licences of everything the kit uses. |
| `skills/` | The two Claude Code skills (copied for you by setup). |
| `formats/driver_training/` | The look of the driver videos (style, road pieces, vehicles). |
| `engine/` | The program that checks and renders the videos. |
| `glossary/` | Agreed Pidgin terms and how to say them. |
| `lessons/` | Your lesson folders (you create these). |
| `videos/` | The finished videos (made for you). |

## Quick start

```
powershell -ExecutionPolicy Bypass -File .\setup.ps1
powershell -ExecutionPolicy Bypass -File .\test.ps1
claude
```

Then ask Claude Code: "make a driver training video from lessons/<slug>". `SETUP_GUIDE.md` explains the rest.

## Current limits and next steps

- Only the straight road, the slip road join and the slip road exit are drawn so far. The T-junction,
  crossroads, roundabout and lay-by come next.
- A video needs real lesson content from you and a Pidgin speaker to approve the script and record the lines.
  The kit does not research or invent road rules.
- Renders run on the CPU and take a few minutes per video. Use `--draft` for quick previews.

Licences of the parts the kit uses are in `THIRD_PARTY_LICENCES.md`.
