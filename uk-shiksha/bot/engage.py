"""Student-attraction features (free, automatic) + the self-learning "strategist".

- Daily Telegram QUIZ polls (UK Board class 10/12 MCQs, Telegram's own quiz mode) -> students come back every day.
- Board exam COUNTDOWN line on the morning post.
- Share line on every caption ("apne class group mein share karo").
- STRATEGIST (weekly, Gemini): reads our numbers + competitor radar and changes the bot's own knobs
  (quiz count/subjects, tip themes, news searches, share line). It can only change these knobs inside safe limits:
  it can never post leaked papers, fake claims, other creators' content, or spam.
"""
import json, os, random, time, traceback
from pathlib import Path

from . import gemini, publish

E = os.getenv
ROOT = Path(__file__).resolve().parent.parent
SF = ROOT / "state" / "strategy.json"
QF = ROOT / "state" / "quiz.json"
EXAM_DAY = (2027, 2, 22)  # UK Board 2027 (proposed date sheet)

DEFAULT = {"quiz_per_day": 2, "quiz_hours": [11, 19],
           "quiz_subjects": ["Class 10 Science", "Class 10 Maths", "Class 12 Physics", "Class 12 Chemistry",
                             "Class 10 Social Science", "Class 12 Biology", "Class 10 Hindi", "Class 12 Maths",
                             "Uttarakhand GK (UKSSSC)"],
           "share_line": "📲 अपने class के WhatsApp group में share करो",
           "extra_themes": [], "extra_queries": [], "notes": ""}

SAFE = ("Never: leaked/viral question papers, 'paper leak' claims, guaranteed questions, fake results, other creators' "
        "names or content, misleading claims, spam. Only real, checked facts and genuine study help.")


def strategy():
    try:
        s = json.loads(SF.read_text())
    except Exception:
        s = {}
    return {**DEFAULT, **s}


def ist():
    return time.gmtime(time.time() + 19800)


def today():
    return time.strftime("%Y-%m-%d", ist())


# ---------------- countdown + share line ----------------
def days_left():
    t = time.mktime((*EXAM_DAY, 0, 0, 0, 0, 0, -1))
    return int((t - time.time() - 19800) // 86400) + 1


def countdown_line():
    d = days_left()
    return f"⏳ UK Board Exam 2027 में सिर्फ {d} दिन बाकी (proposed date sheet: 22 Feb)" if 0 < d <= 120 else ""


def decorate(caption):
    """Adds the share line (and in the morning, the countdown) to a caption, once."""
    s = strategy()
    extra = []
    if ist().tm_hour < 12 and countdown_line() and "दिन बाकी" not in caption:
        extra.append(countdown_line())
    if s["share_line"] and s["share_line"] not in caption:
        extra.append(s["share_line"])
    return caption + ("\n\n" + "\n".join(extra) if extra else "")


# ---------------- daily quiz polls ----------------
QUIZ = """Make ONE multiple-choice quiz question for Uttarakhand students, subject: {subj}.
Level: UK Board / NCERT syllabus (UKSSSC GK: only well-known, stable facts about Uttarakhand).
Must be 100% factually correct, one clearly correct option. Not a question already asked: {done}.
Hindi (Devanagari) is preferred; science/maths terms may stay English.
Return ONLY JSON: {{"q": question (max 200 chars), "options": 4 options (each max 60 chars),
"correct": index 0-3, "why": short explanation (max 150 chars)}}"""


def make_quiz(subj, done):
    j = gemini._post([{"text": QUIZ.format(subj=subj, done="; ".join(done[-25:]))}], temperature=0.6)
    if isinstance(j, list):
        j = next((x for x in j if isinstance(x, dict)), {})
    opts = [str(o)[:100] for o in j.get("options", [])][:4]
    c = j.get("correct")
    if len(opts) != 4 or not isinstance(c, int) or not 0 <= c < 4 or not j.get("q"):
        return None
    return {"q": str(j["q"])[:290], "options": opts, "correct": c, "why": str(j.get("why", ""))[:190]}


def quiz_tick():
    chan = E("TELEGRAM_CHANNEL")
    if not chan or E("DRY_RUN") == "1":
        return
    s = strategy()
    try:
        st = json.loads(QF.read_text())
    except Exception:
        st = {}
    if st.get("day") != today():
        st.update(day=today(), sent=[])
    hour = ist().tm_hour
    due = [h for h in s["quiz_hours"][: s["quiz_per_day"]] if hour >= h and h not in st["sent"]]
    if not due:
        return
    subj = s["quiz_subjects"][st.get("i", 0) % len(s["quiz_subjects"])]
    q = make_quiz(subj, st.get("done", []))
    if q:
        publish._tg("sendPoll", chat_id=chan, question=f"🧠 आज का Quiz ({subj})\n{q['q']}"[:300],
                    options=json.dumps([{"text": o} for o in q["options"]], ensure_ascii=False), type="quiz",
                    correct_option_id=q["correct"], explanation=q["why"], is_anonymous="true")
        st["done"] = (st.get("done", []) + [q["q"][:80]])[-200:]
        st["i"] = st.get("i", 0) + 1
    st["sent"] = st["sent"] + due
    QF.parent.mkdir(exist_ok=True)
    QF.write_text(json.dumps(st, ensure_ascii=False))


# ---------------- strategist (weekly) ----------------
PLAN = """You are the growth strategist of "Uttarakhand Shiksha Update" (Uttarakhand students: UK Board to university,
plus UKSSSC/UKPSC aspirants). Content is posted automatically every hour on YouTube Shorts, Instagram and Telegram.
Our data and this week's competitor radar:
{data}
Current settings: {cur}
Change the settings to get MORE students to follow and come back. You may only change these keys:
"quiz_per_day" (1-4), "quiz_hours" (list of IST hours 9-21, same length or longer), "quiz_subjects" (4-12 items),
"share_line" (one Hindi line asking students to share, max 60 chars), "extra_themes" (up to 6 exam-tip themes),
"extra_queries" (up to 6 Google News searches, each containing Uttarakhand or a Uttarakhand board/university/commission),
"notes" (2-3 Hinglish lines for the owner: what you changed and why).
{safe}
Return ONLY the JSON object with all those keys."""


def plan_week():
    try:
        from . import growth
        g = growth._load()
        data = {"own": g.get("own"), "kind_avg": g.get("kind_avg"), "history": dict(list(g.get("history", {}).items())[-14:]),
                "hot_topics": [h["title"] for h in g.get("hot", [])][:10], "insight": g.get("insight")}
        cur = strategy()
        j = gemini._post([{"text": PLAN.format(data=json.dumps(data, ensure_ascii=False)[:6000],
                                               cur=json.dumps(cur, ensure_ascii=False), safe=SAFE)}], temperature=0.4)
        if isinstance(j, list):
            j = next((x for x in j if isinstance(x, dict)), {})
        new = dict(cur)
        if isinstance(j.get("quiz_per_day"), int):
            new["quiz_per_day"] = max(1, min(4, j["quiz_per_day"]))
        hrs = [h for h in j.get("quiz_hours", []) if isinstance(h, int) and 9 <= h <= 21]
        if len(hrs) >= new["quiz_per_day"]:
            new["quiz_hours"] = sorted(set(hrs))[:4]
        subs = [str(x)[:40] for x in j.get("quiz_subjects", [])]
        if 4 <= len(subs) <= 12:
            new["quiz_subjects"] = subs
        if isinstance(j.get("share_line"), str) and 5 < len(j["share_line"]) <= 70:
            new["share_line"] = j["share_line"]
        new["extra_themes"] = [str(x)[:80] for x in j.get("extra_themes", [])][:6]
        new["extra_queries"] = [str(x)[:80] for x in j.get("extra_queries", [])
                                if any(w in str(x).lower() for w in ("uttarakhand", "uk board", "ubse", "kumaun", "uksssc",
                                                                       "ukpsc", "garhwal", "doon", "sdsuv", "uou"))][:6]
        new["notes"] = str(j.get("notes", ""))[:400]
        new["updated"] = today()
        SF.parent.mkdir(exist_ok=True)
        SF.write_text(json.dumps(new, ensure_ascii=False, indent=1))
        return new
    except Exception:
        traceback.print_exc()


def tick():
    try:
        quiz_tick()
    except Exception:
        traceback.print_exc()
    t = ist()
    s = strategy()
    if t.tm_wday == 6 and t.tm_hour >= 9 and s.get("updated") != today():
        plan_week()
