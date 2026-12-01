# Third party licences

The kit installs or uses the parts below. None of them forbids use inside a company. This file is a plain
summary, not legal advice. The owner of the kit has not yet chosen a licence for the kit's own code.

## Pinned Python packages (from `pyproject.toml`)

| Package | Version | Licence | Notes |
|---|---|---|---|
| manim | 0.22.1 | MIT | Draws the animation. |
| pyyaml | 6.0.4 | MIT | Reads scene files. |
| pillow | 13.0.0 | MIT-CMU (HPND style, permissive) | Images. |
| numpy | 2.5.5 | BSD-3-Clause (with permissive bundled parts) | Maths. |
| pytest | 9.2.0 | MIT | Tests only (`dev` extra). |
| piper-tts | 1.8.0 | GPL-3.0-or-later | English voice engine. Installed on the user's PC by `setup.ps1`. Not bundled or copied into the kit. |

Packages these pull in (checked in the installed environment): all are MIT, BSD, Apache-2.0, ISC, zlib, PSF or
similar permissive licences, with one note: `pycairo` is LGPL-2.1 (or MPL-1.1) and is installed as a normal
separate library, not modified or bundled. Nothing in the set forbids company use.

## About the GPL-3.0 Piper engine

The GPL covers distributing the engine. The kit does not distribute it. Each user installs it from the Python
package index with `setup.ps1`. The kit's own code only calls it through its public Python interface. Do not
copy the Piper package into a zip or product you hand to other people. If you ever change that, take legal advice first.

## Fonts

| Font | Licence | Where |
|---|---|---|
| Inter (Regular, Bold) | SIL Open Font Licence 1.1 | `formats/driver_training/assets/fonts/` and the test format. The licence text is in `OFL.txt` next to the fonts. Free for company use and may be bundled. |

## Voice

| Item | Licence | Notes |
|---|---|---|
| Piper voice `en_US-ljspeech-high` | LJ Speech dataset, public domain | Downloaded by `setup.ps1` from `huggingface.co/rhasspy/piper-voices` into `%LOCALAPPDATA%\vidkit\models\piper\`. Not bundled. |

Pidgin audio is recorded by a person. No Pidgin voice model is used.

## Programs the user installs

| Program | Licence | Notes |
|---|---|---|
| ffmpeg (Gyan.FFmpeg build, installed with winget) | GPL-3.0 build (the Gyan "full" build) | Installed by the user. The kit calls it as a separate program and does not bundle it. |
| Python 3.12 | PSF licence | Installed by the user. |
