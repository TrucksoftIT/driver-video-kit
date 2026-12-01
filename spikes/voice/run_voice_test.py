"""Throwaway voice listening test. Usage: python run_voice_test.py <kokoro|piper|yarngpt2>
One process per engine so peak RAM is per engine. Writes out/<engine>_<lang>_<n>.wav
and out/results_<engine>.json."""
import json
import sys
import time
import wave
from pathlib import Path

import psutil

HERE = Path(__file__).resolve().parent
OUT = HERE / "out"
MODELS = HERE / "models"
OUT.mkdir(exist_ok=True)

LINES = {
    "en": ["Good morning, drivers.", "Today's lesson is short.", "Watch the orange truck."],
    "pcm": ["Good morning, my drivers.", "Today lesson no long.", "Make una watch the orange truck."],
}
KOKORO_VOICE = "af_heart"
YARN_SPEAKER = "idera"


def peak_mb():
    return psutil.Process().memory_info().peak_wset / 1e6


def wav_seconds(path):
    with wave.open(str(path), "rb") as w:
        return w.getnframes() / w.getframerate()


def load_kokoro():
    from kokoro_onnx import Kokoro
    k = Kokoro(str(MODELS / "kokoro" / "kokoro-v1.0.int8.onnx"), str(MODELS / "kokoro" / "voices-v1.0.bin"))

    def synth(text, path):
        import soundfile as sf
        samples, sr = k.create(text, voice=KOKORO_VOICE, speed=1.0, lang="en-us")
        sf.write(str(path), samples, sr, subtype="PCM_16")
    return synth


def load_piper():
    from piper import PiperVoice
    v = PiperVoice.load(str(MODELS / "piper" / "en_US-ljspeech-high.onnx"))

    def synth(text, path):
        with wave.open(str(path), "wb") as w:
            v.synthesize_wav(text, w)
    return synth


def load_yarngpt2():
    import sys as _s
    _s.path.insert(0, str(MODELS / "yarngpt" / "code"))
    import torch
    import torchaudio
    from transformers import AutoModelForCausalLM
    from audiotokenizer import AudioTokenizerV2
    cfg = str(MODELS / "yarngpt" / "wavtokenizer_mediumdata_frame75_3s_nq1_code4096_dim512_kmeans200_attn.yaml")
    ckpt = str(MODELS / "yarngpt" / "wavtokenizer_large_speech_320_24k.ckpt")
    tok = AudioTokenizerV2("saheedniyi/YarnGPT2", ckpt, cfg)
    model = AutoModelForCausalLM.from_pretrained("saheedniyi/YarnGPT2", torch_dtype="auto").to(tok.device)

    def synth(text, path):
        prompt = tok.create_prompt(text, lang="english", speaker_name=YARN_SPEAKER)
        ids = tok.tokenize_prompt(prompt)
        with torch.no_grad():
            out = model.generate(input_ids=ids, temperature=0.1, repetition_penalty=1.1, max_length=4000)
        codes = tok.get_codes(out)
        audio = tok.get_audio(codes)
        import soundfile as sf; sf.write(str(path), audio.squeeze().detach().cpu().numpy(), 24000, subtype="PCM_16")
    return synth


LOADERS = {"kokoro": load_kokoro, "piper": load_piper, "yarngpt2": load_yarngpt2}


def main(engine):
    t0 = time.perf_counter()
    synth = LOADERS[engine]()
    load_s = time.perf_counter() - t0
    rows = []
    for lang, lines in LINES.items():
        for n, text in enumerate(lines, 1):
            path = OUT / f"{engine}_{lang}_{n}.wav"
            t = time.perf_counter()
            synth(text, path)
            syn = time.perf_counter() - t
            aud = wav_seconds(path)
            rows.append(dict(engine=engine, lang=lang, n=n, text=text, wav=path.name, synth_s=round(syn, 2),
                             audio_s=round(aud, 2), rtf=round(syn / aud, 2), peak_ram_mb=round(peak_mb())))
            print(rows[-1], flush=True)
    res = dict(engine=engine, load_s=round(load_s, 2), peak_ram_mb=round(peak_mb()), rows=rows)
    (OUT / f"results_{engine}.json").write_text(json.dumps(res, indent=1))
    print("load_s", res["load_s"], "peak_ram_mb", res["peak_ram_mb"])


if __name__ == "__main__":
    main(sys.argv[1])
