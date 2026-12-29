"""Narayan Road Carriers: pan-India trucker NEWS posters, one every 30 minutes (runs inside the always-on runner).
Google News (last 2 days) -> Gemini writes the poster (only facts from the headline + one general safety/money tip)
-> nrc/templates/poster.html -> Instagram + Facebook via Uplika (NRC_UPLIKA_API_KEY). Free."""
import hashlib, json, os, sys, time, traceback
from pathlib import Path

import requests

NRC = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(NRC.parent / "uk-shiksha"))
from bot import gemini  # noqa: E402
from bot.news import _rss  # noqa: E402

E = os.getenv
STATE = NRC / "state" / "posters.json"
PUB = NRC / "public"
TPL = (NRC / "templates" / "poster.html").as_uri()
U = "https://api.uplika.com/v1"
EVERY_MIN = int(E("NRC_POSTER_EVERY_MIN", "30"))
DAILY_MAX = int(E("NRC_POSTER_DAILY_MAX", "45"))     # Instagram allows ~50 API posts a day
QUERIES = ["truck drivers India", "transport ministry new rule vehicles", "NHAI toll FASTag", "diesel price today India",
           "e-challan new rule India", "commercial vehicle rule India", "highway expressway India trucks", "MoRTH notification",
           "national permit truck", "driving licence rule India", "truck transporters India", "logistics freight rates India",
           "fog highway advisory India", "road safety India trucks", "GST e-way bill transporters", "toll plaza new rule",
           "electric truck India", "vehicle fitness test rule India", "overloading trucks fine", "highway closed traffic advisory"]
BAD = ("california", "usa", "u.s.", "canada", "america", "uk ", "australia", "murder", "killed", "dead", "death", "dies", "encounter", "clash", "protest", "strike", "hartal", "arrest",
       "bjp", "congress", "election", "rape", "violence", "terror", "shot", "riot", "communal")

PROMPT = """You make a Hindi news poster for Indian truck drivers (page "Narayan Road Carriers").
News headline ({src}, {date}): "{title}"
Use ONLY facts in this headline: no extra dates, numbers or names. It must be useful for truck drivers / transporters
anywhere in India. It MUST be news from India (not USA, Canada or other countries) (rules, fines, toll, diesel, permits, highways, weather/road closures, safety, freight, schemes).
If not useful, or about crime, violence, deaths, politics, protests or strikes, return {{"skip": true}}.
Return ONLY JSON:
{{"tag": 1-3 English CAPS words for the tape (e.g. "NAYA NIYAM", "TOLL UPDATE", "DIESEL RATE", "ROAD ALERT"),
 "headline": Hindi headline max 9 words (English words like Truck, Toll, FASTag may stay),
 "highlight": 1-3 words that appear in the headline,
 "facts": 2-3 {{"k": Hindi label max 2 words, "v": value max 5 words}} only from the headline,
 "tip": one short general tip for drivers on this topic (max 12 words, clearly general advice),
 "caption": Hinglish caption: hook line, 2-3 lines starting "👉 " with the facts, "💬 <simple question> 👇",
            "🔁 Kisi driver bhai ko bhejo", "➕ Follow karo, roz ki truck khabar",
 "hashtags": 6 hashtags including "#truckdriver" and "#truckkhabar",
 "mood": "serious" or ""}}"""


FUN = """You create ONE brand-new Pinterest-style poster idea for Indian truck drivers (page "Narayan Road Carriers").
Style: desi meme / punchy line, Hinglish (Roman script), relatable trucker life: highway, dhaba, malik (owner), toll, diesel,
loading, ghar ki yaad, neend, traffic police, kohra, tyre, family, mehnat, safety. Funny or motivating, never insulting.
Mode: {mode}.
  meme  -> "lines": 2-3 objects {{"who": short CAPS speaker like "MALIK", "DRIVER", "BIWI", "CHHOTU", "TOLL WALA", "text": max 16 words}}
  quote -> "kicker": 2-4 words, "quote": max 10 words (strong, memorable)
  bold  -> "stack": 3-5 short CAPS chunks that read as one desi line (e.g. "DIESEL","KA RATE","SUNKAR","DIL"), "kicker": 2-3 words ending "..."
Never name a real person, celebrity, actor, politician, brand, film or song. No politics, religion jokes, vulgarity or alcohol.
Must be NEW: not like any of these earlier ones: {done}
Return ONLY JSON: {{"mode": "{mode}", ...fields above..., "highlight": 1-2 words from the text to colour,
 "who": "R" (Ramesh, driver ~45) or "C" (Chhotu, young helper), "smile": 0-1, "arm": "none"|"stop"|"shock",
 "caption": Hinglish caption 2-3 lines + "💬 <question> 👇" + "➕ Follow karo, roz naye truck posters",
 "hashtags": 6 hashtags incl. "#truckdriver" "#trucklife", "key": 3-6 lowercase words naming the idea}}"""


def fun(st):
    modes = ["meme", "quote", "bold"]
    mode = modes[st.get("fun_i", 0) % 3]
    st["fun_i"] = st.get("fun_i", 0) + 1
    done = st.get("fun_done", [])[-80:]
    for _ in range(2):
        j = gemini._post([{"text": FUN.format(mode=mode, done="; ".join(done))}], temperature=1.0)
        if isinstance(j, list):
            j = next((x for x in j if isinstance(x, dict)), {})
        if not j:
            continue
        txt = " ".join([j.get("quote", ""), " ".join(j.get("stack", [])), " ".join(l.get("text", "") for l in j.get("lines", []))]).lower()
        k = hashlib.sha1((j.get("key", "") or txt).encode()).hexdigest()[:12]
        if txt.strip() and k not in st.get("fun_keys", []):
            st.setdefault("fun_keys", []).append(k); st["fun_keys"] = st["fun_keys"][-800:]
            st.setdefault("fun_done", []).append(j.get("key") or txt[:60]); st["fun_done"] = st["fun_done"][-200:]
            j["mode"] = mode
            return j
    return None


def ist():
    return time.gmtime(time.time() + 19800)


def load():
    try:
        return json.loads(STATE.read_text())
    except Exception:
        return {}


def _h():
    return {"authorization": f"Bearer {E('NRC_UPLIKA_API_KEY')}", "content-type": "application/json"}


def pick(st):
    seen = set(st.get("keys", []))
    i = st.get("q", 0)
    for n in range(len(QUERIES)):
        q = QUERIES[(i + n) % len(QUERIES)]
        try:
            items = _rss(q)
        except Exception as e:
            print("[nrc-poster] rss", q, e); continue
        for it in sorted(items, key=lambda x: x["age"]):
            k = hashlib.sha1(it["title"].lower().encode()).hexdigest()[:12]
            if k in seen or it["age"] > 2 * 86400 or any(w in it["title"].lower() for w in BAD):
                continue
            st.setdefault("keys", []).append(k)
            j = gemini._post([{"text": PROMPT.format(src=it["src"], date=it["date"], title=it["title"])}], temperature=0.3)
            if isinstance(j, list):
                j = next((x for x in j if isinstance(x, dict)), {})
            if j and not j.get("skip") and j.get("headline"):
                st["q"] = (i + n + 1) % len(QUERIES)
                j.update(source=it["src"], link=it["link"])
                return j
    st["q"] = (i + 1) % len(QUERIES)
    return None


def render(info, out):
    from playwright.sync_api import sync_playwright
    data = {k: info.get(k) for k in ("tag", "headline", "highlight", "facts", "tip", "source", "mood", "mode", "lines",
                                     "quote", "kicker", "stack", "who", "smile", "arm")}
    data.update(date=time.strftime("%d %b %Y", ist()), accent=int(time.time() // 1800))
    with sync_playwright() as pw:
        b = pw.chromium.launch(args=["--disable-dev-shm-usage"])
        pg = b.new_page(viewport={"width": 1080, "height": 1350})
        pg.add_init_script("window.POSTER = " + json.dumps(data, ensure_ascii=False))
        pg.goto(TPL); pg.wait_for_function("document.title==='READY'", timeout=30000)
        pg.screenshot(path=str(out), type="jpeg", quality=90); b.close()
    return out


def publish(img, info):
    acc = {}
    for a in requests.get(f"{U}/accounts", headers=_h(), timeout=30).json().get("data", []):
        acc.setdefault(a.get("platform"), a.get("id"))
    ids = [acc[p] for p in ("instagram", "facebook") if acc.get(p)]
    r = requests.post(f"{U}/media/presign", headers=_h(), timeout=60, json={
        "fileName": img.name, "contentType": "image/jpeg", "bytes": img.stat().st_size}).json()
    with open(img, "rb") as f:
        requests.put(r["uploadUrl"], data=f, headers={"content-type": r.get("contentType", "image/jpeg")}, timeout=300).raise_for_status()
    requests.post(f"{U}/media/{r['id']}/complete", headers=_h(), timeout=120).raise_for_status()
    src = f"\n\nSource: {info['source']}" if info.get("source") else ""
    cap = info["caption"].strip() + src + "\n\n" + " ".join(info.get("hashtags", [])[:6])
    p = requests.post(f"{U}/posts", headers={**_h(), "Idempotency-Key": f"nrcp-{img.stem}"}, timeout=120,
                      json={"content": cap[:2150], "accountIds": ids, "mediaIds": [r["id"]], "wait": True})
    print("[nrc-poster]", p.status_code, p.text[:200])
    return p.status_code < 300


def tick(force=False):
    if not E("NRC_UPLIKA_API_KEY") and not force:
        return
    st = load()
    day = time.strftime("%Y-%m-%d", ist())
    if st.get("day") != day:
        st.update(day=day, n=0)
    if not force and (time.time() - st.get("last", 0) < (EVERY_MIN - 3) * 60 or st["n"] >= DAILY_MAX):
        return
    try:
        # alternate: trending trucker news <-> fresh fun poster (meme / quote / bold); news first when there is some
        want_news = st.get("i", 0) % 2 == 0
        st["i"] = st.get("i", 0) + 1
        info = (pick(st) or fun(st)) if want_news else (fun(st) or pick(st))
        if info:
            PUB.mkdir(exist_ok=True)
            img = PUB / f"np_{time.strftime('%Y%m%d_%H%M', ist())}.jpg"
            render(info, img)
            ok = publish(img, info) if E("NRC_UPLIKA_API_KEY") else False
            st["n"] += 1 if ok else 0
            st["last"] = time.time()
            st.setdefault("log", []).append({"t": time.strftime("%F %H:%M", ist()), "h": info.get("headline") or info.get("quote") or info.get("mode"), "ok": ok})
            st["log"] = st["log"][-100:]; st["keys"] = st.get("keys", [])[-600:]
            for old in sorted(PUB.glob("np_*.jpg"))[:-20]:
                old.unlink()
            return img, info
    except Exception:
        traceback.print_exc()
    finally:
        STATE.parent.mkdir(exist_ok=True)
        STATE.write_text(json.dumps(st, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    for _ in range(int(sys.argv[1]) if len(sys.argv) > 1 else 1):
        r = tick(force=True)
        if r:
            print("made", r[0]); print(json.dumps(r[1], ensure_ascii=False, indent=1))
