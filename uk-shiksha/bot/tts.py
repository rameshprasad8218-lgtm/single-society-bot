"""Voice for the Shorts.
Main: Google AI Studio (Gemini TTS, free key). Backup: ElevenLabs (if ELEVENLABS_API_KEY is set).
Each line is voiced separately so the video knows exactly when every line starts and ends."""
import base64, io, os, subprocess, tempfile, time, wave

import numpy as np
import requests

SR = 24000
GEMINI_TTS_MODEL = os.getenv("GEMINI_TTS_MODEL", "gemini-2.5-flash-preview-tts")
TTS_MODELS = list(dict.fromkeys([GEMINI_TTS_MODEL, "gemini-3.1-flash-tts-preview", "gemini-2.5-flash-preview-tts", "gemini-2.5-pro-preview-tts", "gemini-2.5-flash-lite-preview-tts"]))
GEMINI_VOICE = os.getenv("GEMINI_VOICE", "Kore")
STYLE = os.getenv("VOICE_STYLE", "Read this like a friendly, energetic Hindi news presenter for students. "
                  "Clear, natural pace, small pause at commas:")


def _gemini(text, voice=None, style=None):
    key = os.environ["GEMINI_API_KEY"]
    style = style or STYLE
    prompts = [f"{style} {text}", f"Say in Hindi, clearly and naturally: {text}", text]
    models = [m for m in TTS_MODELS for _ in (0, 1)]
    for i, model in enumerate(models):
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}"
        body = {"contents": [{"parts": [{"text": prompts[i % len(prompts)]}]}],
                "generationConfig": {"responseModalities": ["AUDIO"],
                                     "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voice or GEMINI_VOICE}}}}}
        try:
            r = requests.post(url, json=body, timeout=120)
        except requests.RequestException as e:
            print(f"[tts] request error {e}"); time.sleep(10); continue
        if r.status_code == 200:
            try:
                part = r.json()["candidates"][0]["content"]["parts"][0]["inlineData"]
                return np.frombuffer(base64.b64decode(part["data"]), dtype=np.int16).astype(np.float32) / 32768
            except (KeyError, IndexError, TypeError):
                print(f"[tts] {model} gave no audio (try {i+1}): {r.text[:200]}")
                time.sleep(6); continue
        print(f"[tts] {model} {r.status_code} {r.text[:160]}")
        time.sleep(25 * (i + 1) if r.status_code == 429 else 8)
    raise RuntimeError("gemini tts failed")


def _eleven(text):
    key, voice = os.environ["ELEVENLABS_API_KEY"], os.getenv("ELEVENLABS_VOICE_ID", "")
    r = requests.post(f"https://api.elevenlabs.io/v1/text-to-speech/{voice}",
                      headers={"xi-api-key": key}, timeout=120,
                      json={"text": text, "model_id": "eleven_multilingual_v2"})
    r.raise_for_status()
    with tempfile.NamedTemporaryFile(suffix=".mp3") as f:
        f.write(r.content); f.flush()
        raw = subprocess.run(["ffmpeg", "-v", "error", "-i", f.name, "-f", "s16le", "-ac", "1", "-ar", str(SR), "-"],
                             capture_output=True, check=True).stdout
    return np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768


def _trim(x, thr=0.01):
    idx = np.where(np.abs(x) > thr)[0]
    if len(idx) == 0:
        return x
    return x[max(0, idx[0] - 1200): idx[-1] + 2400]


def voice_lines(lines, lead=0.35, gap=0.28, tail=1.2):
    """Returns (audio float32 @24k, timings [{text,start,end}])."""
    use_eleven = os.getenv("ELEVENLABS_API_KEY") and os.getenv("ELEVENLABS_VOICE_ID") and os.getenv("VOICE_ENGINE") == "elevenlabs"
    chunks, timings, t = [np.zeros(int(lead * SR), np.float32)], [], lead
    for i, line in enumerate(lines):
        try:
            a = _eleven(line) if use_eleven else _gemini(line)
        except Exception:
            if os.getenv("ELEVENLABS_API_KEY") and os.getenv("ELEVENLABS_VOICE_ID") and not use_eleven:
                a = _eleven(line)
            else:
                raise
        a = _trim(a)
        timings.append({"text": line, "start": round(t, 3), "end": round(t + len(a) / SR, 3)})
        chunks += [a, np.zeros(int(gap * SR), np.float32)]
        t += len(a) / SR + gap
        if not use_eleven and i < len(lines) - 1:
            time.sleep(7)  # stay inside free-tier per-minute limit
    chunks.append(np.zeros(int(tail * SR), np.float32))
    return np.concatenate(chunks), timings


def envelope(audio, fps=30):
    hop = SR // fps
    n = len(audio) // hop
    e = np.array([np.sqrt(np.mean(audio[i * hop:(i + 1) * hop] ** 2)) for i in range(n)])
    return (e / (e.max() + 1e-6)).round(3).tolist()


def write_wav(path, audio, sr=SR):
    a = np.clip(audio, -1, 1)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
        w.writeframes((a * 32767).astype(np.int16).tobytes())
