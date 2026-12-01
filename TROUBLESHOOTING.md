# Troubleshooting

## ffmpeg not found

Run `winget install Gyan.FFmpeg`. Close PowerShell, open it again, and run `ffmpeg -version`.
If that prints a version, run `setup.ps1` again.

## Wrong Python version

The kit needs Python 3.12 exactly. Run `py -3.12 --version`. If that fails, run `winget install Python.Python.3.12`,
reopen PowerShell, and run `setup.ps1` again. If an old `.venv` folder was made with another Python, delete the
`.venv` folder and run `setup.ps1` again.

## The voice download failed

Check your internet connection and run `setup.ps1` again. It skips what it already has.
You can also download the two files by hand from
`https://huggingface.co/rhasspy/piper-voices/tree/main/en/en_US/ljspeech/high`
(`en_US-ljspeech-high.onnx` and `en_US-ljspeech-high.onnx.json`) and put them in
`%LOCALAPPDATA%\vidkit\models\piper\`.

## Pidgin is blocked by the approval gate

The final Pidgin video needs a Pidgin speaker's name in `script.md`, on the line `pcm_approved_by:`.
Ask the speaker to read the Pidgin lines, then ask Claude to record their approval.
A draft (`--draft`) works before approval and is marked DRAFT.

## Recordings are missing

The message lists each missing file, for example `lessons\<slug>\pcm\hook.wav`. Record those lines and put the
files in that folder. Run the voice step again until nothing is missing.

## The checker reports errors

Read `videos\<slug>\check-report.md`. Each problem says what is wrong and where. Fix the script or scene
(ask Claude to do it), then render again. Never edit the video file.

## Warnings about merges

A merge warning means a vehicle may not have a safe gap at the speed you gave it. Change the speed, the start
time, or the traffic, and check again. Warnings do not stop a render, but look at the pictures.

## Renders are slow

A final render takes a few minutes on the CPU. For quick previews add `--draft`, which makes a small 720p
video with a DRAFT mark. The first text drawing in a render takes several seconds. That is normal.
Close other heavy programs while rendering.
