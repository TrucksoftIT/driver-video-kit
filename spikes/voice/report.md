# Voice listening test report (Task 1b)

Machine: Windows 11, 8 logical CPUs, CPU only, Python 3.12.10, venv `spikes/voice/.venv`. Date 2026-11-30.
The owner listens via `listen.html` (open in a browser). RTF = synthesis seconds / audio seconds. Each engine ran in its own process; RAM is peak working set.

## Licence summary (from half A)

| Engine | Verdict | Note |
|---|---|---|
| Kokoro (kokoro-onnx 0.6.1, int8 model) | OK | Code MIT, weights Apache-2.0 |
| Piper `en_US-ljspeech-high` | OK for the voice; engine is GPL-3.0 | MODEL_CARD confirms dataset LJ Speech, public domain, "trained from scratch" (no lessac/ryan base). GPL applies only if the kit redistributes the Piper code. |
| YarnGPT2 | UNCLEAR | MIT code, Apache-2.0 weights, but training audio is Nigerian movies and podcasts with no data licence |

## Results (Kokoro and Piper numbers are from a clean, uncontended re-run; YarnGPT2 ran while another test and downloads ran, so its RTF is inflated by perhaps 2x, which does not change the verdict)

| Engine | Lang | Voice / speaker | RTF (3 lines) | Peak RAM | Load time | WAVs | Verdict |
|---|---|---|---|---|---|---|---|
| kokoro | en | af_heart | 1.50, 1.59, 1.31 | 248 MB | 3.6 s | kokoro_en_1..3.wav | usable |
| kokoro | pcm (Pidgin text, English model) | af_heart | 1.19, 1.16, 1.18 | 248 MB | same process | kokoro_pcm_1..3.wav | listen |
| piper | en | ljspeech-high (single female) | 0.72, 0.64, 0.65 | 254 MB | 1.9 s | piper_en_1..3.wav | usable |
| piper | pcm | ljspeech-high | 0.74, 0.71, 0.67 | 254 MB | same process | piper_pcm_1..3.wav | listen |
| yarngpt2 | en | idera (Nigerian accent) | 75.8, 86.5, 57.0 | 2479 MB | 53.9 s | yarngpt2_en_1..3.wav | DROPPED (>10x) |
| yarngpt2 | pcm | idera | 61.7, 50.6, 55.9 | 2479 MB | same process | yarngpt2_pcm_1..3.wav | DROPPED (>10x) |

Raw per-wav numbers (synthesis s, audio s) are in `out/results_<engine>.json`.

## Problems hit

- GitHub release downloads were slow (about 40 KB/s to 1 MB/s) and the Kokoro int8 model was silently truncated once (68 MB of 92.4 MB); resumed with `curl -C -` and checked the size (92,361,271 bytes). Hugging Face was fast.
- `pip install outetts==0.2.3` fails on Windows: its dependency `pesq` needs Microsoft Visual C++ Build Tools. Workaround: `pip install --no-deps outetts==0.2.3` plus only the imports YarnGPT2's tokenizer needs (loguru, mecab-python3, unidic-lite, openai-whisper, scipy, encodec). A colleague would hit this on a clean PC, which is a strong install-friction mark against YarnGPT2.
- The WavTokenizer checkpoint (Google Drive via gdown) is 1.75 GB, not the ~0.5 GB estimated in half A. Total YarnGPT2 footprint 2.5 GB plus torch.
- torchaudio 2.11 `save` needs torchcodec; replaced with soundfile.
- YarnGPT2 audio clips are only about 1.1 to 1.6 s each, short for the text, so the output may be clipped or rushed; the owner should listen before drawing conclusions. It is moot given speed.
- YarnGPT2 needs the repo cloned (`github.com/saheedniyi02/yarngpt`, plain git clone, not a pip package). No `trust_remote_code` was used anywhere.
- Pidgin text is read by English models as plain English (expected). Listen to judge whether Kokoro or Piper pronunciation of "una" and "no long" is tolerable; otherwise the Pidgin path needs a human recording or a real Pidgin model.
