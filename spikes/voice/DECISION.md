# Voice decision

Decided by Samuel Sholarin on 30 Nov 2026, after listening to `listen.html` (results in `report.md`).

| Language | Engine | Speaker | Source | Licence |
|---|---|---|---|---|
| English (`en`) | `piper` (pip package `piper-tts`, OHF-Voice) | `en_US-ljspeech-high` | https://huggingface.co/rhasspy/piper-voices (`en/en_US/ljspeech/high/`) | Voice: LJ Speech, public domain (trained from scratch). Engine: GPL-3.0, installed by setup on the user's PC, not bundled in the kit. |
| Pidgin (`pcm`) | `recorded` | a Pidgin speaker reads each line | n/a | n/a |

Dropped:
- YarnGPT2: far too slow on CPU (real-time factor 51 to 87), 2.5 GB RAM, `outetts` needs MSVC build tools on Windows, unclear training-data licence.
- Kokoro: licence-clear and natural, but Samuel preferred Piper for English.
- 9jaLingo, MMS-TTS-pcm, SoroTTS: not tested (licences non-commercial or unclear).
- No free local voice reads Pidgin naturally, so Pidgin uses a human recording.
