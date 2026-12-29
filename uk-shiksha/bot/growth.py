"""Growth engine (runs inside the always-on runner, free, no Claude needed).

1. Competitor radar (daily): finds the Uttarakhand-education videos getting the most views this week on YouTube,
   tracks those channels, and turns their hottest topics into Google News searches + tip themes for our bot.
   We never copy their videos or put their names in our titles: we only learn WHICH topics students want now,
   then post real news on those topics from real sources.
2. Own stats: YouTube subs/views per video, Telegram members, Instagram followers.
3. Learning: which kind of post (news / notice / tips) gets more views -> the hourly mix follows it.
4. Weekly report (Sunday ~10 AM IST) to the owner on Telegram.
5. After every YouTube upload: add to the right playlist + a comment with the Telegram link.

YouTube API quota (10,000/day; one upload = 1,600): search = 100 each (3/week), everything else 1-50.
"""
import json, os, re, time, traceback
from pathlib import Path

import requests

from . import gemini, publish

E = os.getenv
ROOT = Path(__file__).resolve().parent.parent
GS = ROOT / "state" / "growth.json"
YT = "https://www.googleapis.com/youtube/v3"
OUR_CHANNEL = E("YT_CHANNEL_ID", "UCEUBBqc44YMijF694647tRw")
SEARCHES = ["Uttarakhand board exam news", "उत्तराखंड बोर्ड परीक्षा", "Uttarakhand university exam news",
            "UKSSSC news", "Kumaun University news"]
EDU = re.compile(r"board|exam|result|admit|university|vishwavidyalaya|विश्वविद्यालय|परीक्षा|रिजल्ट|परिणाम|बोर्ड|"
                 r"college|कॉलेज|school|स्कूल|student|छात्र|uksssc|ukpsc|ubse|kumaun|कुमाऊं|sdsuv|hnbgu|garhwal univ|"
                 r"admission|प्रवेश|scholarship|छात्रवृत्ति|syllabus|date ?sheet|semester|सेमेस्टर|vacancy|भर्ती|teacher|शिक्षक|"
                 r"शिक्षा|education|class 10|class 12|10th|12th|हाईस्कूल|इंटर", re.I)
PLAYLISTS = {"news": "Uttarakhand Education News", "tips": "Exam Tips - Uttarakhand Students",
             "notice": "Official Notices - UK Board & Universities"}


def _load():
    try:
        return json.loads(GS.read_text())
    except Exception:
        return {}


def _save(g):
    GS.parent.mkdir(exist_ok=True)
    GS.write_text(json.dumps(g, ensure_ascii=False, indent=1))


def ist():
    return time.gmtime(time.time() + 19800)


def today():
    return time.strftime("%Y-%m-%d", ist())


_tok = {"v": None, "t": 0}


def token():
    if _tok["v"] and time.time() - _tok["t"] < 3000:
        return _tok["v"]
    if not E("YT_REFRESH_TOKEN"):
        return None
    r = requests.post("https://oauth2.googleapis.com/token", data={
        "client_id": E("YT_CLIENT_ID"), "client_secret": E("YT_CLIENT_SECRET"),
        "refresh_token": E("YT_REFRESH_TOKEN"), "grant_type": "refresh_token"}, timeout=60).json()
    _tok.update(v=r.get("access_token"), t=time.time())
    return _tok["v"]


def yt(path, method="GET", **params):
    tok = token()
    if not tok:
        return {}
    h = {"Authorization": f"Bearer {tok}"}
    if method == "GET":
        r = requests.get(f"{YT}/{path}", params=params, headers=h, timeout=60)
    else:
        body = params.pop("body")
        r = requests.post(f"{YT}/{path}", params=params, headers=h, json=body, timeout=60)
    j = r.json()
    if "error" in j:
        print("[growth] yt", path, str(j["error"].get("message"))[:200])
    return j


def _age_h(iso):
    t = time.mktime(time.strptime(iso[:19], "%Y-%m-%dT%H:%M:%S")) - time.timezone
    return max(1.0, (time.time() - t) / 3600)


def _stats(ids):
    out = []
    for i in range(0, len(ids), 50):
        j = yt("videos", part="snippet,statistics", id=",".join(ids[i:i + 50]))
        for v in j.get("items", []):
            s, sn = v.get("statistics", {}), v["snippet"]
            views = int(s.get("viewCount", 0))
            out.append({"id": v["id"], "title": sn["title"], "channel": sn["channelTitle"], "cid": sn["channelId"],
                        "views": views, "likes": int(s.get("likeCount", 0)), "comments": int(s.get("commentCount", 0)),
                        "age_h": round(_age_h(sn["publishedAt"]), 1),
                        "vph": round(views / _age_h(sn["publishedAt"]), 1)})
    return out


# ---------------- 1. competitor radar ----------------
def discover(g):
    """Weekly: YouTube search for this week's most-viewed Uttarakhand education videos (3 searches = 300 units)."""
    after = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() - 7 * 86400))
    k = g.get("search_i", 0)
    ids = []
    for q in [SEARCHES[(k + n) % len(SEARCHES)] for n in range(3)]:
        j = yt("search", part="id", q=q, type="video", order="viewCount", publishedAfter=after,
               regionCode="IN", relevanceLanguage="hi", maxResults=25)
        ids += [x["id"]["videoId"] for x in j.get("items", []) if x.get("id", {}).get("videoId")]
    g["search_i"] = k + 3
    vids = [v for v in _stats(list(dict.fromkeys(ids))) if v["cid"] != OUR_CHANNEL and EDU.search(v["title"])]
    chans = g.get("competitors", {})
    for v in vids:
        c = chans.setdefault(v["cid"], {"name": v["channel"], "hits": 0})
        c["hits"] += 1; c["name"] = v["channel"]
    g["competitors"] = dict(sorted(chans.items(), key=lambda x: -x[1]["hits"])[:15])
    g["last_discover"] = today()
    return vids


def track(g):
    """Daily: latest uploads of the tracked channels (~3 units per channel)."""
    vids = []
    ids = list(g.get("competitors", {}))[:12]
    if not ids:
        return vids
    j = yt("channels", part="contentDetails,statistics", id=",".join(ids))
    for c in j.get("items", []):
        info = g["competitors"].get(c["id"], {})
        info["subs"] = int(c["statistics"].get("subscriberCount", 0))
        info["videos"] = int(c["statistics"].get("videoCount", 0))
        up = c["contentDetails"]["relatedPlaylists"]["uploads"]
        p = yt("playlistItems", part="contentDetails", playlistId=up, maxResults=10)
        vids += [x["contentDetails"]["videoId"] for x in p.get("items", [])]
    out = [v for v in _stats(vids) if v["age_h"] < 24 * 7]
    for cid in ids:  # drop channels that stopped posting education content
        mine = [v for v in out if v["cid"] == cid]
        if mine and not any(EDU.search(v["title"]) for v in mine):
            g["competitors"][cid]["miss"] = g["competitors"][cid].get("miss", 0) + 1
            if g["competitors"][cid]["miss"] >= 3:
                g["competitors"].pop(cid, None)
    return [v for v in out if EDU.search(v["title"])]


LEARN = """You help "Uttarakhand Shiksha Update" grow. These are the most-viewed Uttarakhand education videos this week
(title, views per hour). Work out WHAT students are searching for right now.
{rows}
Return ONLY JSON: {{"queries": up to 6 short Google News search queries (English, each must contain "Uttarakhand" or a
Uttarakhand board/university/commission name) for these hot topics,
"themes": up to 5 short exam-tip themes (English) students want now,
"insight": one simple Hinglish line: what kind of content is winning this week}}
Never include any YouTube channel or creator name."""


def learn_topics(g, vids):
    top = sorted(vids, key=lambda v: -v["vph"])[:20]
    g["hot"] = [{k: v[k] for k in ("title", "channel", "views", "vph", "id")} for v in top[:10]]
    if not top:
        return
    rows = "\n".join(f"- {v['title']} ({v['vph']}/h)" for v in top)
    try:
        j = gemini._post([{"text": LEARN.format(rows=rows)}], temperature=0.3)
        if isinstance(j, list):
            j = next((x for x in j if isinstance(x, dict)), {})
        names = {v["channel"].lower() for v in top}
        g["queries"] = [q for q in j.get("queries", [])[:6] if not any(n and n in q.lower() for n in names)]
        g["themes"] = j.get("themes", [])[:5]
        g["insight"] = j.get("insight", "")
    except Exception as e:
        print("[growth] learn failed", e)


# ---------------- 2/3. own stats + learning ----------------
def own(g):
    s = {}
    j = yt("channels", part="statistics,contentDetails", id=OUR_CHANNEL)
    if j.get("items"):
        c = j["items"][0]
        s["yt_subs"] = int(c["statistics"].get("subscriberCount", 0))
        s["yt_views"] = int(c["statistics"].get("viewCount", 0))
        s["yt_videos"] = int(c["statistics"].get("videoCount", 0))
        p = yt("playlistItems", part="contentDetails", playlistId=c["contentDetails"]["relatedPlaylists"]["uploads"],
               maxResults=50)
        mine = _stats([x["contentDetails"]["videoId"] for x in p.get("items", [])])
        s["top"] = [{k: v[k] for k in ("title", "views", "likes", "id")} for v in sorted(mine, key=lambda v: -v["views"])[:3]]
        kinds = {}
        for v in mine:
            k = "tips" if "tips" in v["title"].lower() else "news"
            kinds.setdefault(k, []).append(v["views"])
        g["kind_avg"] = {k: round(sum(x) / len(x), 1) for k, x in kinds.items()}
    try:
        chan = E("TELEGRAM_CHANNEL")
        if chan:
            s["tg_members"] = publish._tg("getChatMemberCount", chat_id=chan)
    except Exception as e:
        print("[growth] tg count", e)
    try:
        if E("UPLIKA_API_KEY"):
            r = requests.get(f"{publish.U}/accounts", headers=publish._uh(), timeout=30).json()
            for a in r.get("data") or r.get("accounts") or []:
                if a.get("platform") == "instagram":
                    for key in ("followers", "followersCount", "followerCount"):
                        if a.get(key) is not None:
                            s["ig_followers"] = a[key]
                    m = a.get("metrics") or a.get("stats") or {}
                    if isinstance(m, dict) and s.get("ig_followers") is None:
                        s["ig_followers"] = m.get("followers") or m.get("followersCount")
    except Exception as e:
        print("[growth] ig count", e)
    hist = g.setdefault("history", {})
    hist[today()] = {k: v for k, v in s.items() if k != "top"}
    g["history"] = dict(sorted(hist.items())[-60:])
    g["own"] = s


def tips_share(g=None):
    g = g if g is not None else _load()
    return _share(g)


def _share(g):
    """0..1: how much of the 'no news' slots should be tips vs. hot-topic searches. Learns from our own views."""
    a = g.get("kind_avg", {})
    if a.get("tips") and a.get("news"):
        return 0.7 if a["tips"] > 1.4 * a["news"] else 0.3 if a["news"] > 1.4 * a["tips"] else 0.5
    return 0.5


# ---------------- 4. weekly report ----------------
def _delta(g, key, days=7):
    h = g.get("history", {})
    ks = sorted(h)
    if len(ks) < 2:
        return ""
    old = next((h[k] for k in ks if k >= time.strftime("%Y-%m-%d", time.gmtime(time.time() + 19800 - days * 86400))), h[ks[0]])
    a, b = old.get(key), h[ks[-1]].get(key)
    return f" ({'+' if (b or 0) - (a or 0) >= 0 else ''}{(b or 0) - (a or 0)})" if a is not None and b is not None else ""


def report(g):
    o = g.get("own", {})
    L = ["📊 *Uttarakhand Shiksha Update — weekly growth report*", ""]
    L.append(f"▶️ YouTube: {o.get('yt_subs', '?')} subs{_delta(g, 'yt_subs')} · {o.get('yt_views', '?')} views{_delta(g, 'yt_views')} · {o.get('yt_videos', '?')} videos")
    L.append(f"✈️ Telegram: {o.get('tg_members', '?')} members{_delta(g, 'tg_members')}")
    if o.get("ig_followers") is not None:
        L.append(f"📸 Instagram: {o['ig_followers']} followers{_delta(g, 'ig_followers')}")
    if o.get("top"):
        L += ["", "🏆 Hamare top videos:"] + [f"{i+1}. {v['title'][:60]} — {v['views']} views" for i, v in enumerate(o["top"])]
    if g.get("hot"):
        L += ["", "🔥 Is hafte niche mein sabse zyada chal raha (competitors):"]
        L += [f"{i+1}. {v['title'][:55]} — {v['channel'][:25]} ({int(v['vph'])}/hr)" for i, v in enumerate(g["hot"][:5])]
    comp = sorted(g.get("competitors", {}).values(), key=lambda c: -c.get("subs", 0))[:5]
    if comp:
        L += ["", "👥 Competitors:"] + [f"• {c['name'][:30]} — {c.get('subs', '?')} subs" for c in comp]
    if g.get("insight"):
        L += ["", f"💡 {g['insight']}"]
    if g.get("queries"):
        L += ["", "🤖 Bot ab in topics pe focus kar raha hai: " + ", ".join(g["queries"][:4])]
    st = _strat()
    if st.get("notes"):
        L += ["", "🧠 Bot ne is hafte khud ye badlav kiye:", st["notes"],
              f"(Quiz: {st.get('quiz_per_day')}/din · share line: {st.get('share_line')})"]
    ka = g.get("kind_avg", {})
    if ka:
        L += [f"📈 Avg views: news {ka.get('news', '-')} · tips {ka.get('tips', '-')} → mix khud adjust ho raha hai"]
    publish.tg_text(E("TELEGRAM_OWNER_CHAT"), "\n".join(L).replace("*", ""))


# ---------------- 5. after each upload ----------------
def after_upload(vid, title, kind):
    if not vid:
        return
    g = _load()
    try:
        pl = g.setdefault("playlists", {})
        k = kind if kind in PLAYLISTS else "news"
        if k not in pl:
            j = yt("playlists", "POST", part="snippet,status", body={
                "snippet": {"title": PLAYLISTS[k], "description": "Uttarakhand Shiksha Update — " + PLAYLISTS[k]},
                "status": {"privacyStatus": "public"}})
            if j.get("id"):
                pl[k] = j["id"]
        if pl.get(k):
            yt("playlistItems", "POST", part="snippet", body={"snippet": {
                "playlistId": pl[k], "resourceId": {"kind": "youtube#video", "videoId": vid}}})
        yt("commentThreads", "POST", part="snippet", body={"snippet": {"videoId": vid, "topLevelComment": {"snippet": {
            "textOriginal": "📢 Har update sabse pehle Telegram pe: t.me/ukshikshaupdate\n"
                            "Aapka exam / university kaunsa hai? Comment karo 👇"}}}})
    except Exception:
        traceback.print_exc()
    _save(g)


# ---------------- scheduler (called every runner round) ----------------
def tick():
    if not E("YT_REFRESH_TOKEN"):
        return
    g = _load()
    t = ist()
    try:
        if g.get("last_track") != today() and t.tm_hour >= 6:
            vids = []
            if not g.get("competitors") or (t.tm_wday == 6 and g.get("last_discover") != today()):
                vids += discover(g)
            vids += track(g)
            learn_topics(g, list({v["id"]: v for v in vids}.values()))
            own(g)
            g["last_track"] = today()
            _save(g)
        if t.tm_wday == 6 and t.tm_hour >= 10 and g.get("last_report") != today():
            report(g)
            g["last_report"] = today()
            _save(g)
    except Exception:
        traceback.print_exc()
        _save(g)


def _strat():
    try:
        from . import engage
        return engage.strategy()
    except Exception:
        return {}


def hot_queries():
    return list(dict.fromkeys(_strat().get("extra_queries", []) + _load().get("queries", [])))


def hot_themes():
    return list(dict.fromkeys(_strat().get("extra_themes", []) + _load().get("themes", [])))
