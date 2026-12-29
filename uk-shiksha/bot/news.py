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


def next_update(done_keys, done_heads, topic_i):
    """Returns (info dict, used_topic) or (None, False)."""
    done = "; ".join((done_heads + done_keys)[-40:]) or "none"
    j = _ask(NEWS_PROMPT.replace("{done}", done))
    if j and j.get("found") and j.get("_grounded") and j.get("headline") and j.get("key") not in done_keys:
        return j, False
    topic = TOPICS[topic_i % len(TOPICS)]
    j = _ask(EXPLAIN_PROMPT.replace("{topic}", topic).replace("{done}", done))
    if j and j.get("found") and j.get("_grounded") and j.get("headline"):
        return j, True
    return None, False
