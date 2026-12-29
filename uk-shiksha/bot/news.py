"""Hourly fresh update: Gemini + Google Search finds the newest real Uttarakhand education news
(UK Board, universities, UKSSSC/UKPSC, scholarships, admissions) that we haven't posted, with its source.
If there is no new news, it makes an evergreen explainer (a university / exam A-to-Z fact card) instead."""
import json, os, re, time

import requests

from .gemini import MODELS

API = "https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent?key={k}"

FORMAT = """Return ONLY one JSON object (no markdown):
{"found": true/false,
 "kind": "news" or "explainer",
 "category": one of "result","exam_date","last_date","admit_card","admission","scholarship","holiday","notice",
 "tag": 1-3 English words for a tape label,
 "short": who it is about, max 3 words (e.g. "UK Board", "Kumaun Univ", "UKSSSC"),
 "headline": Hindi headline max 6 words,
 "highlight": 1-3 words that appear inside headline,
 "facts": up to 3 {"k": max 3 words, "v": max 5 words},
 "detail": one Hindi line: what students should do now (max 14 words),
 "script": 6 short Hindi lines (Devanagari, numbers as words) for a 25-30 second narrated Short; first line a hook,
           last line exactly "ऐसे ही हर update सबसे पहले पाने के लिए follow करें",
 "caption": Hindi caption 2-4 lines naming the source,
 "hashtags": 5 hashtags,
 "source_name": website/newspaper name,
 "source_url": the article or official page URL,
 "key": a short unique id for this story (lowercase words joined by -)}"""

NEWS_PROMPT = """You are the news desk of "Uttarakhand Shiksha Update" (students of Uttarakhand, school to university).
Use Google Search. Find ONE real education news story about Uttarakhand published in the last 3 days:
UK Board (UBSE), Kumaun University, Sri Dev Suman (SDSUV), HNB Garhwal (HNBGU), Uttarakhand Open University (UOU),
Uttarakhand Technical University (UTU), Doon University, UKSSSC/UKPSC exams, scholarships, admissions, school holidays.
Skip these stories we already posted: {done}.
Rules: ONLY facts written in the source. Never guess dates or numbers. If you can't find a new real story
from the last 3 days, set "found": false.
Simple Hindi (Devanagari); words like Result, Exam, Form, Admit Card may stay English.
""" + FORMAT

EXPLAIN_PROMPT = """You write for "Uttarakhand Shiksha Update". Use Google Search to check facts.
Make ONE evergreen explainer card about: {topic}.
Only facts you verified from official or reliable sources (name them). No dates that might be out of date.
Skip these earlier ones: {done}. Set "kind": "explainer", "found": true, "category": "notice".
Simple Hindi (Devanagari).
""" + FORMAT

TOPICS = ["Kumaun University: kitne campus, kaun se course", "Sri Dev Suman University: kahan hai, kaun se colleges",
          "HNB Garhwal University: central university kyun hai", "Uttarakhand Open University se distance degree",
          "UTU (Veer Madho Singh Bhandari) engineering admission", "UK Board result kaise check karein (official websites)",
          "UKSSSC kya hai aur kaun si exams leta hai", "UKPSC kaun si exams leta hai", "Doon University ke courses",
          "Uttarakhand me scholarship portal (official)", "DigiLocker se UK Board marksheet kaise nikale",
          "CUET UG se Uttarakhand ki central university me admission", "ITI Uttarakhand admission basics",
          "Uttarakhand Sanskrit University", "GB Pant University Pantnagar ke courses", "AIIMS Rishikesh me courses",
          "IIT Roorkee ke baare me 5 facts", "NIT Uttarakhand Srinagar", "Uttarakhand Board ka head office kahan hai",
          "Back paper / improvement exam kya hota hai (UK universities)"]


def _ask(prompt):
    key = os.environ["GEMINI_API_KEY"]
    body = {"contents": [{"parts": [{"text": prompt}]}], "tools": [{"google_search": {}}],
            "generationConfig": {"temperature": 0.4}}
    for m in MODELS:
        r = requests.post(API.format(m=m, k=key), json=body, timeout=180)
        if r.status_code != 200:
            print(f"[news] {m} {r.status_code} {r.text[:200]}")
            if r.status_code == 429:
                time.sleep(20)
            continue
        try:
            cand = r.json()["candidates"][0]
            txt = "".join(p.get("text", "") for p in cand["content"]["parts"])
            j = json.loads(re.search(r"\{.*\}", txt, re.S).group(0))
            src = [c["web"] for c in cand.get("groundingMetadata", {}).get("groundingChunks", []) if "web" in c]
            j["_grounded"] = len(src)
            if src and not j.get("source_url", "").startswith("http"):
                j["source_url"] = src[0].get("uri", "")
            return j
        except Exception as e:
            print(f"[news] {m} parse failed {e}")
    return None


import hashlib
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime

from . import gemini

QUERIES = ["Uttarakhand Board exam", "UBSE result", "Kumaun University exam", "Sri Dev Suman University",
           "HNB Garhwal University", "Uttarakhand Open University", "UKSSSC", "UKPSC", "Uttarakhand scholarship students",
           "Uttarakhand school holiday", "Doon University admission", "Uttarakhand Technical University"]

WRITE = """You write for "Uttarakhand Shiksha Update" (Uttarakhand students, school to university).
News headline (from {src}, {date}): "{title}"
Use ONLY the facts in this headline. Do not add dates, numbers or details that are not in it.
It must be directly about Uttarakhand education: schools, colleges, universities, exams, results, admissions,
recruitment exams, scholarships or school closures. Weather, crime, politics or general news -> "found": false
(weather only if the headline itself says schools/colleges are closed).
Never write about leaked or "viral" question papers, paper-leak claims or "guaranteed questions": -> "found": false.
Simple Hindi (Devanagari); words like Result, Exam, Form, Admit Card may stay English.
""" + FORMAT


def _rss(q):
    url = "https://news.google.com/rss/search?q=" + requests.utils.quote(q + " when:3d") + "&hl=en-IN&gl=IN&ceid=IN:en"
    r = requests.get(url, timeout=30, headers={"User-Agent": "Mozilla/5.0"})
    r.raise_for_status()
    out = []
    for it in ET.fromstring(r.content).iter("item"):
        title = (it.findtext("title") or "").strip()
        src = (it.findtext("source") or "").strip()
        if src and title.endswith(" - " + src):
            title = title[: -len(src) - 3]
        try:
            age = time.time() - parsedate_to_datetime(it.findtext("pubDate")).timestamp()
        except Exception:
            age = 0
        out.append({"title": title, "src": src or "News", "link": it.findtext("link") or "", "age": age,
                    "date": it.findtext("pubDate") or ""})
    return out


def next_update(done_keys, done_heads, topic_i):
    """Newest real news (Google News RSS, last 3 days) turned into a post; else a fresh tips post.
    Returns (info, used_topic)."""
    seen = set(done_keys)
    items = []
    try:
        from . import growth
        hot = growth.hot_queries(); themes = growth.hot_themes(); share = growth.tips_share()  # learned from competitors + our views
    except Exception:
        hot, themes, share = [], [], 0.5
    for q in hot + QUERIES[topic_i % len(QUERIES):] + QUERIES[: topic_i % len(QUERIES)]:
        try:
            for it in _rss(q):
                k = "n-" + hashlib.sha1(it["title"].lower().encode()).hexdigest()[:12]
                if k not in seen and it["age"] < 3 * 86400 and "uttarakhand" in (it["title"] + q).lower():
                    it["key"] = k; items.append(it)
        except Exception as e:
            print("[news] rss", q, e)
        if len(items) >= 6:
            break
    items.sort(key=lambda x: x["age"])
    for it in items[:3]:
        try:
            j = gemini._post([{"text": WRITE.replace("{src}", it["src"]).replace("{date}", it["date"]).replace("{title}", it["title"])}],
                             temperature=0.3)
        except Exception as e:
            print("[news] write failed", e); return None, True
        if j and j.get("found") and j.get("headline"):
            j.update(key=it["key"], kind="news", source_name=it["src"], source_url=it["link"])
            return j, True
        done_keys.append(it["key"])  # not useful: don't look at it again
    try:
        pool = themes + gemini.TIP_THEMES if themes and (topic_i % 10) < share * 10 else gemini.TIP_THEMES
        tip = gemini.fresh_tip(pool[topic_i % len(pool)], done_heads, with_script=True)
        tip.update(kind="tips", category="tips", key="t-" + hashlib.sha1(tip["headline"].encode()).hexdigest()[:10],
                   short="Exam Tips", source_name="Uttarakhand Shiksha Update",
                   facts=[{"k": l[2] if len(l) > 2 else "✅", "v": l[0]} for l in tip["list"][:3]],
                   caption=tip["headline"] + "\n\n" + "\n".join(f"{i+1}. {l[0]}" for i, l in enumerate(tip["list"])))
        return tip, True
    except Exception as e:
        print("[news] tip failed", e)
    return None, False
