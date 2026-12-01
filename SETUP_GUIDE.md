# Setup guide

This guide is for someone who has not seen the kit before. You do not need to be a developer.

## What you need

- A Windows 10 or 11 PC.
- Claude Code, installed and signed in.
- About 10 GB of free disk space.
- 8 GB of memory (16 GB is better).
- Internet, once, for setup. After that the kit works offline.

## Set up (about 15 minutes)

1. Open PowerShell. Install Python and ffmpeg (skip a line if you already have it):

   ```
   winget install Python.Python.3.12
   winget install Gyan.FFmpeg
   ```

   Close PowerShell and open it again so it sees the new programs.
2. Unzip the kit (or clone it) into a short folder, for example `C:\driver-video-kit`.
3. In PowerShell, go to that folder and run setup:

   ```
   cd C:\driver-video-kit
   powershell -ExecutionPolicy Bypass -File .\setup.ps1
   ```

   It installs the kit, downloads the English voice (about 110 MB) and installs the two Claude Code skills.
   It is safe to run again.
4. Run the check:

   ```
   powershell -ExecutionPolicy Bypass -File .\test.ps1
   ```

   It takes a few minutes. It must print `PASS`. It leaves two 10 second sample videos in `videos\_smoke`.
   If it does not print PASS, see `TROUBLESHOOTING.md`.
5. If Claude Code was open during setup, close it and open it again.

## Make your first video

1. Pick a short name for the lesson, in lowercase with dashes, for example `joining-the-expressway`. This is the slug.
2. Copy `skills\driver-training-video\templates\lesson-content.md` to `lessons\<slug>\lesson-content.md`.
3. Open that file and fill in every field: the rule, where it is written, key points, common mistakes and what the driver must do.
   Claude uses only what you write. It does not add road rules from anywhere else.
4. Open Claude Code in the kit folder and ask:

   > make a driver training video from lessons/<slug>

5. Claude writes the English and Pidgin script, checks it, and shows you a draft. Read it and tell Claude what to change.

## The Pidgin steps

The English voice is made on the PC. The Pidgin voice is a person.

1. A Pidgin speaker reads the Pidgin script and approves it. Claude then writes their name in the script.
   Without this approval, Claude cannot make the final Pidgin video.
2. Claude lists every Pidgin line with the exact file name to record, for example `lessons\<slug>\pcm\hook.wav`.
3. The speaker records one line per file, in a quiet room, one voice, mono wav, and you put the files in `lessons\<slug>\pcm\`.
4. Claude checks that no file is missing, then makes the final videos.

## Where the videos land

In `videos\<slug>\`:

- `en.mp4` and `pcm.mp4`: the finished videos
- `en.srt` and `pcm.srt`: subtitles
- `frames.png`: a picture sheet to check the look
- `check-report.md`: anything the checker warned about

## Make a new video style

Ask Claude Code: "use the video format maker to make a new format from this reference video".
Claude studies the reference, builds the road pieces and a matching skill, and installs it.

## Something went wrong?

Open `TROUBLESHOOTING.md`.
