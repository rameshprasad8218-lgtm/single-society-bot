"""Google Gemini (free API from Google AI Studio): reads the official notice and writes
poster text + a short video script. Only facts from the notice are allowed."""
import base64, json, os, re, time

import requests

API = "https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent?key={k}"
MODEL = os.getenv("GEMINI_MODEL", "gemini-flash-latest")
MODELS = list(dict.fromkeys([MODEL, "gemini-flash-latest", "gemini-3.5-flash", "gemini-2.5-flash", "gemini-flash-lite-latest"]))

PROMPT = """You write for "Uttarakhand Shiksha Update", a news channel for Uttarakhand students and parents.
Read the OFFICIAL notice attached (from: {source}; link text: "{title}").

Rules:
- Use ONLY facts written in the notice. Never guess dates, numbers, names or links.
- If the notice is not useful to students (tenders, staff matters, internal meetings, purchase,
  faculty recruitment) or you cannot read it clearly, set "relevant": false.
- Write in simple Hindi (Devanagari). English words students use (Result, Exam, Form, Admit Card,
  Semester, B.Sc, Online) may stay in English letters.
- Dates as "10 जनवरी 2027".

Return ONLY JSON:
{{
 "relevant": true/false,
 "category": one of "result","exam_date","last_date","admit_card","admission","scholarship","holiday","notice",
 "tag": 1-3 English words for a caution-tape label, e.g. "RESULT OUT","LAST DATE","EXAM DATES","ADMIT CARD","NEW NOTICE",
 "headline": short Hindi headline, max 6 words, e.g. "B.Sc 3rd Sem का Result जारी",
 "highlight": the 1-3 most important words of the headline (must appear inside headline),
 "facts": up to 3 objects {{"k": label max 3 words, "v": value max 5 words}} (dates, class/course, fees, website),
 "detail": one Hindi line telling students what to do now (max 14 words),
 "video_worthy": true only if it affects many students (results, exam dates, last dates, admit cards, big rule change),
 "script": 5 to 7 short Hindi lines (Devanagari only, numbers written as words) for a 25-35 second narrated Short:
           line 1 = hook question or alert, middle = the facts, last = "ऐसे ही हर update सबसे पहले पाने के लिए follow करें",
 "caption": Instagram caption in Hindi, 2-3 lines, with the official website named,
 "hashtags": 5 hashtags, e.g. "#UttarakhandNews" "#KumaunUniversity"
}}"""


def _post(parts, temperature=0.2, tries=2):
    key = os.environ["GEMINI_API_KEY"]
    body = {"contents": [{"parts": parts}],
            "generationConfig": {"temperature": temperature, "responseMimeType": "application/json"}}
    for m in MODELS:
        for i in range(tries):
            try:
                r = requests.post(API.format(m=m, k=key), json=body, timeout=150)
            except requests.RequestException as e:
                print(f"[gemini] {m} request error {e}"); time.sleep(8); continue
            if r.status_code == 200:
                try:
                    txt = r.json()["candidates"][0]["content"]["parts"][0]["text"]
                    return json.loads(re.sub(r"^```json|```$", "", txt.strip()))
                except Exception as e:
                    print(f"[gemini] {m} bad reply {e}: {r.text[:200]}"); time.sleep(5); continue
            print(f"[gemini] {m} {r.status_code} {r.text[:200]}")
            if r.status_code in (400, 403, 404):
                break  # model gone / not allowed: next model
            time.sleep(20 * (i + 1) if r.status_code == 429 else 8)
    raise RuntimeError("gemini failed")


def fetch(url):
    h = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/124 Safari/537.36"}
    try:
        return requests.get(url, headers=h, timeout=60)
    except requests.exceptions.SSLError:
        return requests.get(url, headers=h, timeout=60, verify=False)


def summarize(item):
    r = fetch(item["url"])
    r.raise_for_status()
    ctype = r.headers.get("content-type", "")
    parts = [{"text": PROMPT.format(source=item["source_name"], title=item["title"])}]
    if "pdf" in ctype or item["url"].lower().endswith(".pdf"):
        if len(r.content) > 18_000_000:
            raise RuntimeError("pdf too big")
        parts.append({"inline_data": {"mime_type": "application/pdf",
                                      "data": base64.b64encode(r.content).decode()}})
    else:
        text = re.sub(r"<[^>]+>", " ", r.text)
        parts.append({"text": "NOTICE PAGE TEXT:\n" + re.sub(r"\s+", " ", text)[:20000]})
    out = _post(parts)
    out.setdefault("facts", [])
    out["facts"] = out["facts"][:3]
    return out
