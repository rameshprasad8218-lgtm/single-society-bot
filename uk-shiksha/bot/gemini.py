"""Google Gemini (free API from Google AI Studio): reads the official notice and writes
poster text + a short video script. Only facts from the notice are allowed."""
import base64, json, os, re, time

import requests

API = "https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent?key={k}"
MODEL = os.getenv("GEMINI_MODEL", "gemini-flash-latest")
MODELS = list(dict.fromkeys([MODEL, "gemini-flash-latest", "gemini-3.5-flash", "gemini-3.5-flash-lite", "gemini-flash-lite-latest"]))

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


TIP_THEMES = ["UK Board exam preparation", "exam day tips", "semester exam tips (Kumaun/SDSUV/HNBGU/UOU)",
    "how to fill university online forms correctly", "after result: next steps", "back paper / improvement exam",
    "smart study hacks", "admit card checklist", "scholarships for Uttarakhand students", "career options after 12th",
    "motivation and stress", "parents' guide to board exams", "time table planning", "important websites for UK students",
    "competitive exams after graduation (UKSSSC, UKPSC basics)", "college admission documents checklist",
    "how to read a mark sheet / CGPA", "phone and social media control while studying", "revision in last 30 days",
    "writing better answers in board exams"]


def fresh_tip(theme, avoid, with_script=False):
    """A brand-new tips post (and optional voiced Short script) on a theme. General advice only, no dates or numbers
    that need checking."""
    prompt = f"""You write for "Uttarakhand Shiksha Update" (Uttarakhand school + university students).
Make ONE fresh tips post on: {theme}.
Do NOT repeat these earlier headlines: {avoid[-40:]}.
Rules: general, always-true advice only. No exam dates, no fees, no deadlines, no fake facts or statistics.
Simple Hindi (Devanagari); common English words (Exam, Result, Form, Admit Card, Semester) may stay English.
Return ONLY JSON:
{{"tag": 1-3 English words for a tape label (e.g. "EXAM TIPS","SMART STUDY","CAREER GUIDE"),
 "headline": Hindi headline max 6 words with a number, e.g. "Semester Exam में 5 गलतियाँ मत करना",
 "highlight": 1-3 words from the headline,
 "list": exactly 5 items, each [bold point max 5 words, explanation max 8 words, one emoji],
 "hashtags": 5 hashtags{', "script": 6 short Hindi lines (Devanagari, numbers as words) for a 25-30 second narrated Short: line 1 a hook question, then the tips, last line exactly "ऐसे ही हर update सबसे पहले पाने के लिए follow करें"' if with_script else ''}}}"""
    return _post([{"text": prompt}], temperature=0.9)
