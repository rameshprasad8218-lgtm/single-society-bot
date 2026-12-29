"""Narayan Road Carriers auto-Shorts (free, runs inside the always-on GitHub runner).

Every day (from NRC_START) it makes 3 papercut Shorts with the locked cast (Ramesh, Chhotu, Narayan truck):
  slot 1  Truck Khabar        - real trucking news from the last 3 days (Google News), facts only from the headline
  slot 2  Truck ka Science / Paisa ka Hisaab - evergreen explainer, only well-known facts
  slot 3  Sadak Ki Kahaniyan  - a short fictional highway story with one real safety fact
Voices: Gemini TTS (Ramesh = deep, Chhotu = young). Visuals: nrc/templates/video.html (coded papercut).
Posting: Uplika REST (NRC_UPLIKA_API_KEY) to YouTube + Instagram + Facebook, scheduled at 6:00 / 7:30 / 9:00 PM IST.
"""
import hashlib, json, os, subprocess, sys, time, traceback
from pathlib import Path

import requests

NRC = Path(__file__).resolve().parent.parent
REPO = NRC.parent
sys.path.insert(0, str(REPO / "uk-shiksha"))
from bot import gemini, tts, video as ukvideo  # noqa: E402  (shared free Gemini + TTS + music mix)
from bot.news import _rss  # noqa: E402

E = os.getenv
STATE = NRC / "state" / "nrc.json"
PUB = NRC / "public"
TPL = (NRC / "templates" / "video.html").as_uri()
FPS = 24
U = "https://api.uplika.com/v1"
SLOTS = ["18:00", "19:30", "21:00"]  # IST, same every day
VOICE = {"R": E("NRC_VOICE_R", "Charon"), "C": E("NRC_VOICE_C", "Puck")}
STYLE = {"R": "Speak as Ramesh, a calm, experienced Indian truck driver in his 40s, warm Hindi, natural pace:",
         "C": "Speak as Chhotu, a curious, cheerful 20-year-old truck helper, lively Hindi, natural pace:"}
NEWS_Q = ["new traffic rule trucks India", "truck drivers India", "transport ministry trucks rule", "NHAI toll FASTag", "diesel price India",
          "highway truck accident India", "truck e-challan", "commercial vehicle new rule India", "truck strike India",
          "driving licence new rule India", "expressway trucks"]
EVERGREEN = ["Truck ka Science: ek truck ke kitne tyre aur kyun", "Truck ka Science: air brake kaise kaam karta hai",
             "Truck ka Science: overload truck kyun palat-ta hai", "Truck ka Science: blind spot kahan hota hai",
             "Truck ka Science: ghat pe low gear kyun", "Truck ka Science: raat mein high beam ka nuksaan",
             "Paisa ka Hisaab: diesel ka kharcha per km kaise nikale", "Paisa ka Hisaab: ek trip ka munafa kaise ginein",
             "Paisa ka Hisaab: tyre ki umar badha kar paisa bachao", "Truck ka Science: engine ko garam hone se kaise bachayein",
             "Truck ka Science: reflective tape kyun zaroori", "Paisa ka Hisaab: FASTag ka balance aur penalty",
             "Truck ka Science: aquaplaning kya hai", "Truck ka Science: kohre mein truck kaise chalayein",
             "Paisa ka Hisaab: insurance claim ke 3 zaroori kaam", "Truck ka Science: battery thand mein kyun baith jaati"]
STORIES = ["dhabe pe raat", "ghat pe brake garam", "kohre mein overtaking", "galat parking pe hadsa tala",
           "neend aayi to kya kiya", "toll pe jhagda", "baarish mein phislan", "Chhotu ki pehli lambi trip",
           "tyre phata highway pe", "maal ki rassi dheeli", "raat ko bina light khada truck", "ambulance ko raasta"]

SCRIPT = """You write a 30-38 second Hindi YouTube Short for the trucking channel "Narayan Road Carriers".
Cast (cartoon): Ramesh (R, experienced driver, ~45) and Chhotu (C, his young helper, ~20). They talk to each other.
Format: {fmt}
Topic / source: {topic}
{rules}
Do NOT repeat any of these earlier videos: {done}
Never name any YouTuber, creator or channel. No fake numbers. No paper-leak/scam claims. Respectful language.

Return ONLY JSON:
{{"series": "{series}",
 "lines": 6 or 7 objects {{"who": "R" or "C", "say": the spoken line in Devanagari Hindi (numbers as words, max 14 words),
          "text": the same line in Roman Hinglish for captions, "tag": 1-3 WORD English/Hinglish CAPS sticker (e.g. "10 SAAL JAIL"),
          "big": optional short number/value to show big (e.g. "₹10,000", "60 KM/H") or "", "mood": "happy"|"serious"|"worried"|""}},
   line 1 = Chhotu's shocking hook question (first 2 seconds must grab), last line = Chhotu asks viewers a question for comments,
 "yt_title": Hinglish title under 70 chars with CAPS hook word + 1 emoji + " | {series} #shorts",
 "caption": Hinglish caption: hook line, then "💬 <question> 👇", then 3-4 lines starting with "👉 " with the facts,
            then "🔁 Kisi driver bhai ko bhejo" and "➕ Follow karo, roz naye raaz",
 "hashtags": 6 hashtags starting with "#shorts" and including "#truckdriver",
 "tags": 10-12 YouTube tags, the last one exactly "narayan road carriers",
 "topic_key": 3-6 lowercase words naming the topic}}"""

RULES = {
    "news": "State the news fact from this headline ONCE (only what the headline says: no new dates, numbers or names). "
            "Then give 3-4 practical, well-known tips for truck drivers about that topic (general advice, clearly not part of "
            "the news). Every line must say something new: no repeating. If the headline is about crime, violence, police "
            "encounters, politics, protests, strikes, deaths or is not useful for Indian truck drivers, return {\"skip\": true}.",
    "ever": "Use only well-established, widely known facts. If something is a belief or not proven, say so (\"pakka saboot nahi\").",
    "story": "A short fictional story (Ramesh and Chhotu on the highway) that ends with ONE real, well-known safety lesson. "
             "Add \"Kahani kaalpanik hai, facts asli hain.\" at the end of the caption.",
}


def ist():
    return time.gmtime(time.time() + 19800)


def today():
    return time.strftime("%Y-%m-%d", ist())


def load():
    try:
        return json.loads(STATE.read_text())
    except Exception:
        return {}


def save(s):
    STATE.parent.mkdir(exist_ok=True)
    STATE.write_text(json.dumps(s, ensure_ascii=False, indent=1))


# ---------------- Uplika ----------------
def _h():
    return {"authorization": f"Bearer {E('NRC_UPLIKA_API_KEY')}", "content-type": "application/json"}


def accounts():
    r = requests.get(f"{U}/accounts", headers=_h(), timeout=30).json()
    out = {}
    for a in r.get("data") or []:
        if a.get("status", "active") == "active":
            out.setdefault(a.get("platform"), a.get("id"))
    return out


def recent_titles():
    try:
        r = requests.get(f"{U}/posts", headers=_h(), params={"limit": 100}, timeout=60).json()
        return [(p.get("content") or "").split("\n")[0][:70] for p in r.get("data", [])]
    except Exception:
        return []


def upload(path):
    path = Path(path)
    r = requests.post(f"{U}/media/presign", headers=_h(), timeout=60, json={
        "fileName": path.name, "contentType": "video/mp4", "bytes": path.stat().st_size, "aiGenerated": True}).json()
    with open(path, "rb") as f:
        requests.put(r["uploadUrl"], data=f, headers={"content-type": r.get("contentType", "video/mp4")}, timeout=900).raise_for_status()
    requests.post(f"{U}/media/{r['id']}/complete", headers=_h(), timeout=120).raise_for_status()
    return r["id"]


def schedule(mp4, s, slot):
    acc = accounts()
    ids = [acc[p] for p in ("youtube", "instagram", "facebook") if acc.get(p)]
    if not ids:
        raise RuntimeError("no NRC accounts on Uplika")
    mid = upload(mp4)
    cap = s["caption"].strip() + "\n\n" + " ".join(s.get("hashtags", [])[:6])
    when = f"{today()}T{slot}:00+05:30"
    body = {"content": cap[:2150], "accountIds": ids, "mediaIds": [mid], "scheduledAt": when, "options": {
        "youtube": {"title": s["yt_title"][:95], "tags": s.get("tags", [])[:15], "categoryId": "2", "privacyStatus": "public",
                    "content": cap[:4800]},
        "instagram": {"contentType": "reel"},
        "facebook": {"contentType": "reel", "title": s["yt_title"].split("|")[0].strip()[:90]}}}
    r = requests.post(f"{U}/posts", headers={**_h(), "Idempotency-Key": f"nrc-{mp4.name}"}, json=body, timeout=120)
    print("[nrc] schedule", r.status_code, r.text[:300])
    r.raise_for_status()
    return r.json().get("id")


def retry_youtube():
    """Uplika's shared YouTube limit sometimes runs out: retry yesterday's failed YouTube targets once."""
    try:
        r = requests.get(f"{U}/posts", headers=_h(), params={"status": "failed,partial", "limit": 20}, timeout=60).json()
        for p in r.get("data", []):
            if any(t.get("errorCode") == "youtube_daily_cap" for t in p.get("targets", [])):
                q = requests.post(f"{U}/posts/{p['id']}/retry", headers=_h(), timeout=60)
                print("[nrc] retry", p["id"], q.status_code)
    except Exception as e:
        print("[nrc] retry failed", e)


# ---------------- script ----------------
def write_script(slot_i, st):
    done = st.get("titles", [])[-60:] + recent_titles()
    seen = set(st.get("news_keys", []))
    if slot_i == 0:
        items = []
        for q in NEWS_Q:
            try:
                for it in _rss(q):
                    k = hashlib.sha1(it["title"].lower().encode()).hexdigest()[:12]
                    bad = any(w in it["title"].lower() for w in ("murder", "killed", "dead", "death", "encounter", "clash",
                                                                   "protest", "strike", "hartal", "police", "arrest", "bjp",
                                                                   "congress", "election", "minister slams", "violence"))
                    if k not in seen and it["age"] < 3 * 86400 and not bad:
                        it["key"] = k; items.append(it)
            except Exception as e:
                print("[nrc] rss", e)
            if len(items) >= 6:
                break
        for it in sorted(items, key=lambda x: x["age"])[:4]:
            st.setdefault("news_keys", []).append(it["key"])
            j = gemini._post([{"text": SCRIPT.format(fmt="Truck Khabar (news)", series="Truck Khabar",
                                                      topic=f'"{it["title"]}" ({it["src"]}, {it["date"]})', rules=RULES["news"],
                                                      done="; ".join(done[-40:]))}], temperature=0.5)
            if isinstance(j, dict) and not j.get("skip") and j.get("lines"):
                j["source"] = it["src"]
                return j
    if slot_i in (0, 1):
        k = st.get("ever_i", 0); st["ever_i"] = k + 1
        topic = EVERGREEN[k % len(EVERGREEN)]
        series = "Paisa ka Hisaab" if topic.startswith("Paisa") else "Truck ka Science"
        return gemini._post([{"text": SCRIPT.format(fmt=series, series=series, topic=topic, rules=RULES["ever"],
                                                    done="; ".join(done[-40:]))}], temperature=0.6)
    k = st.get("story_i", 0); st["story_i"] = k + 1
    return gemini._post([{"text": SCRIPT.format(fmt="Sadak Ki Kahaniyan (story)", series="Sadak Ki Kahaniyan",
                                                topic=STORIES[k % len(STORIES)], rules=RULES["story"],
                                                done="; ".join(done[-40:]))}], temperature=0.8)


# ---------------- video ----------------
def build(s, out_mp4, work):
    work = Path(work); work.mkdir(parents=True, exist_ok=True)
    lines = [l for l in s["lines"] if l.get("say")][:8]
    import numpy as np
    chunks, timings, t = [np.zeros(int(0.3 * tts.SR), np.float32)], [], 0.3
    for i, l in enumerate(lines):
        a = tts._trim(tts._gemini(l["say"], VOICE.get(l.get("who"), "Charon"), STYLE.get(l.get("who"))))
        timings.append({**{k: l.get(k, "") for k in ("text", "who", "tag", "big", "mood")}, "start": round(t, 3), "end": round(t + len(a) / tts.SR, 3)})
        chunks += [a, np.zeros(int(0.3 * tts.SR), np.float32)]; t += len(a) / tts.SR + 0.3
        if i < len(lines) - 1:
            time.sleep(7)
    chunks.append(np.zeros(int(1.0 * tts.SR), np.float32))
    voice = np.concatenate(chunks); dur = len(voice) / tts.SR
    wav = work / "mix.wav"; tts.write_wav(wav, ukvideo.mix(voice, timings, dur))
    data = {"lines": timings, "env": tts.envelope(voice, FPS), "dur": dur, "series": s.get("series", "").upper(),
            "seed": int(time.time() // 86400) % 8 + len(timings)}
    from playwright.sync_api import sync_playwright
    silent = work / "silent.mp4"
    with sync_playwright() as pw:
        b = pw.chromium.launch(args=["--disable-dev-shm-usage", "--allow-file-access-from-files"])
        page = b.new_page(viewport={"width": 1080, "height": 1920})
        page.add_init_script("window.VIDEO = " + json.dumps(data, ensure_ascii=False))
        page.goto(TPL); page.wait_for_function("document.title==='READY'", timeout=30000)
        ff = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "image2pipe", "-framerate", str(FPS), "-c:v", "mjpeg", "-i", "-",
                               "-c:v", "libx264", "-preset", "veryfast", "-crf", "24", "-pix_fmt", "yuv420p", str(silent)], stdin=subprocess.PIPE)
        for f in range(int(dur * FPS)):
            page.evaluate(f"render({f / FPS})")
            ff.stdin.write(page.screenshot(type="jpeg", quality=85))
        ff.stdin.close(); ff.wait(); b.close()
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(silent), "-i", str(wav), "-c:v", "copy",
                    "-af", "loudnorm=I=-14:TP=-1.5:LRA=9", "-c:a", "aac", "-b:a", "160k", "-ar", "48000",
                    "-shortest", "-movflags", "+faststart", str(out_mp4)], check=True)
    return dur


# ---------------- daily job (one video per runner round) ----------------
def tick(force=False):
    if not E("NRC_UPLIKA_API_KEY") and not force:
        return
    if today() < E("NRC_START", "2027-01-07") and not force:
        return
    t = ist()
    st = load()
    if st.get("day") != today():
        st.update(day=today(), made=[])
        if E("NRC_UPLIKA_API_KEY"):
            retry_youtube()
    if (t.tm_hour < 6 or t.tm_hour * 60 + t.tm_min > 17 * 60 + 30) and not force:
        save(st); return
    i = len(st["made"])
    if i >= len(SLOTS):
        return
    try:
        s = write_script(i, st)
        if isinstance(s, list):
            s = next((x for x in s if isinstance(x, dict)), None)
        if not s or not s.get("lines"):
            raise RuntimeError("no script")
        PUB.mkdir(exist_ok=True)
        mp4 = PUB / f"nrc_{today()}_{i + 1}.mp4"
        dur = build(s, mp4, NRC / "work" / mp4.stem)
        pid = schedule(mp4, s, SLOTS[i]) if E("NRC_UPLIKA_API_KEY") else None
        st["made"].append({"slot": SLOTS[i], "title": s["yt_title"], "post": pid, "dur": round(dur, 1)})
        st.setdefault("titles", []).append(s["yt_title"]); st["titles"] = st["titles"][-200:]
        st["news_keys"] = st.get("news_keys", [])[-300:]
        for old in sorted(PUB.glob("nrc_*.mp4"))[:-6]:   # keep the repo small
            old.unlink()
        return mp4, s
    except Exception:
        traceback.print_exc()
        st.setdefault("errors", []).append(today()); st["errors"] = st["errors"][-20:]
        if st["errors"].count(today()) == 3 and E("TELEGRAM_OWNER_CHAT"):
            from bot import publish
            publish.tg_text(E("TELEGRAM_OWNER_CHAT"), "⚠️ Truck channel: aaj video banane mein dikkat aa rahi hai (3 baar fail).")
    finally:
        save(st)


def test(slot_i=0):
    """Make one video now (no posting) and send it to the owner on Telegram for review."""
    st = load()
    s = write_script(int(slot_i), st)
    if isinstance(s, list):
        s = next((x for x in s if isinstance(x, dict)), None)
    PUB.mkdir(exist_ok=True)
    mp4 = PUB / f"nrc_test_{int(slot_i) + 1}.mp4"
    dur = build(s, mp4, NRC / "work" / mp4.stem)
    (PUB / f"{mp4.stem}.json").write_text(json.dumps(s, ensure_ascii=False, indent=1))
    from bot import publish
    if E("TELEGRAM_OWNER_CHAT"):
        publish.tg_video(E("TELEGRAM_OWNER_CHAT"), mp4, f"🚛 Truck bot TEST ({dur:.0f}s)\n{s.get('yt_title')}")
    save(st)
    print("made", mp4, dur)


if __name__ == "__main__":
    test(*(sys.argv[1:] or [0]))
