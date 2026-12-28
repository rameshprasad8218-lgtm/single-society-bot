"""Builds the papercut Short: voice (tts.py) -> timings -> frames from templates/video.html -> MP4."""
import json, subprocess
from pathlib import Path

import numpy as np

from . import tts

ROOT = Path(__file__).resolve().parent.parent
TPL = (ROOT / "templates" / "video.html").as_uri()
FPS = 30
SR = tts.SR


def _music(dur):
    """Soft original background bed: warm pad chords + light pluck + shaker. Generated, so no copyright."""
    n = int(dur * SR); t = np.arange(n) / SR
    chords = [(220.0, 277.18, 329.63), (196.0, 246.94, 293.66), (174.61, 220.0, 261.63), (196.0, 246.94, 329.63)]
    pad = np.zeros(n, np.float32); bar = 2.0
    for i in range(int(dur / bar) + 1):
        a, b = int(i * bar * SR), min(n, int((i + 1) * bar * SR))
        if a >= n: break
        tt = t[a:b] - i * bar
        env = np.minimum(1, tt / 0.4) * np.minimum(1, (bar - tt) / 0.4)
        for f in chords[i % 4]:
            pad[a:b] += 0.05 * env * np.sin(2 * np.pi * f * tt) * (0.6 + 0.4 * np.sin(2 * np.pi * 0.5 * tt))
    pl = np.zeros(n, np.float32); beat = 0.5
    notes = [440, 554.37, 659.25, 554.37]
    for k in range(int(dur / beat)):
        a = int(k * beat * SR); m = min(n - a, int(0.35 * SR))
        if m <= 0: break
        tt = np.arange(m) / SR
        pl[a:a + m] += 0.045 * np.exp(-tt * 9) * np.sin(2 * np.pi * notes[k % 4] * tt)
        if k % 2:
            s = min(n - a, int(0.06 * SR)); pl[a:a + s] += 0.02 * np.random.randn(s) * np.exp(-np.arange(s) / SR * 60)
    return pad + pl


def _whoosh(length=0.4):
    m = int(length * SR); tt = np.arange(m) / SR
    noise = np.random.randn(m).astype(np.float32)
    # moving low-pass by running average of varying width
    out = np.convolve(noise, np.ones(18) / 18, mode="same")
    return 0.35 * out * np.sin(np.pi * tt / length) ** 2


def _pop():
    m = int(0.12 * SR); tt = np.arange(m) / SR
    f = 900 - 600 * tt / 0.12
    return 0.35 * np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-tt * 30)


def mix(voice, timings, dur):
    n = int(dur * SR)
    out = np.zeros(n, np.float32)
    out[:len(voice)] += voice[:n] * 1.0
    music = _music(dur)
    # duck music under the voice
    env = np.abs(voice[:n]); env = np.convolve(env, np.ones(4800) / 4800, mode="same")
    duck = 1 - 0.6 * np.clip(env / (env.max() + 1e-6) * 3, 0, 1)
    out += music[:n] * np.pad(duck, (0, n - len(duck)))[:n]
    for i, tm in enumerate(timings):
        if i == 0: continue
        a = int((tm["start"] - 0.25) * SR); w = _whoosh()
        if 0 <= a < n - len(w): out[a:a + len(w)] += w
        a2 = int((tm["start"] + 0.05) * SR); p = _pop()
        if 0 <= a2 < n - len(p): out[a2:a2 + len(p)] += p
    return np.clip(out / max(1.0, np.abs(out).max() / 0.95), -1, 1)


def build(browser, info, out_mp4, workdir):
    """info: gemini dict with script/category/tag/headline/highlight/facts + short."""
    workdir = Path(workdir); workdir.mkdir(parents=True, exist_ok=True)
    voice, timings = tts.voice_lines(info["script"])
    dur = len(voice) / SR
    env = tts.envelope(voice, FPS)
    audio = mix(voice, timings, dur)
    wav = workdir / "mix.wav"; tts.write_wav(wav, audio)
    render_frames(browser, info, timings, env, dur, workdir / "silent.mp4")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(workdir / "silent.mp4"), "-i", str(wav),
                    "-c:v", "copy", "-af", "loudnorm=I=-14:TP=-1.5:LRA=9", "-c:a", "aac", "-b:a", "160k",
                    "-ar", "48000", "-shortest", "-movflags", "+faststart", str(out_mp4)], check=True)
    return out_mp4, dur


def render_frames(browser, info, timings, env, dur, out_path):
    data = {k: info.get(k) for k in ("category", "tag", "headline", "highlight", "facts", "short")}
    data.update(lines=timings, env=env, dur=dur)
    page = browser.new_page(viewport={"width": 1080, "height": 1920})
    page.add_init_script("window.VIDEO = " + json.dumps(data, ensure_ascii=False))
    page.goto(TPL)
    page.wait_for_function("document.title==='READY'", timeout=30000)
    ff = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "image2pipe", "-framerate", str(FPS), "-c:v", "mjpeg",
                           "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-pix_fmt", "yuv420p",
                           str(out_path)], stdin=subprocess.PIPE)
    frames = int(dur * FPS)
    for f in range(frames):
        page.evaluate(f"render({f / FPS})")
        ff.stdin.write(page.screenshot(type="jpeg", quality=88))
    ff.stdin.close(); ff.wait(); page.close()
    return out_path
