"""Uttarakhand Shiksha Update bot.
  python -m bot.main watch   -> every 30 min: approvals + new official notices -> posters (+ video for big news)
  python -m bot.main daily   -> once a day: one evergreen tips poster from content/tips.json
Set DRY_RUN=1 to send everything only to your own Telegram chat (nothing public)."""
import json, os, re, sys, time, traceback
from pathlib import Path

from playwright.sync_api import sync_playwright

from . import gemini, news, poster, publish, tracker, video

ROOT = Path(__file__).resolve().parent.parent
PUB = ROOT / "public"; PUB.mkdir(exist_ok=True)
PENDING = ROOT / "state" / "pending.json"
TGSTATE = ROOT / "state" / "telegram.json"
LOG = ROOT / "state" / "log.jsonl"
E = os.getenv
DRY = E("DRY_RUN", "0") == "1"
OWNER = E("TELEGRAM_OWNER_CHAT")
CHANNEL = OWNER if DRY else E("TELEGRAM_CHANNEL")
MAX_POSTS = int(E("MAX_POSTS_PER_RUN", "4"))
MAX_VIDEOS = int(E("MAX_VIDEOS_PER_RUN", "1"))
AUTO_VIDEO = E("AUTO_VIDEO", "0") == "1"


def jload(p, d):
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else d


def jsave(p, v):
    p.parent.mkdir(exist_ok=True); p.write_text(json.dumps(v, ensure_ascii=False, indent=1), encoding="utf-8")


def log(**kw):
    kw["t"] = time.strftime("%Y-%m-%d %H:%M")
    with LOG.open("a", encoding="utf-8") as f:
        f.write(json.dumps(kw, ensure_ascii=False) + "\n")


def prune_public(days=4):
    cut = time.time() - days * 86400
    for f in PUB.glob("*"):
        if f.stat().st_mtime < cut:
            f.unlink()


def caption_of(info, item):
    tags = " ".join(info.get("hashtags", [])[:5]) or "#UttarakhandNews #UKBoard"
    return f"{info.get('caption', info['headline'])}\n\n🔗 Official notice: {item['url']}\n\n{tags}\n🔔 Follow: @ukshikshaupdate"


def post_poster(path, caption, ig=True):
    from . import engage
    caption = engage.decorate(caption)
    publish.tg_photo(CHANNEL, path, caption)
    if not DRY:
        if ig:
            publish.ig_image(path, caption)
        publish.fb_photo(path, caption)


def publish_video(p, tg=True):
    """p = pending entry. Posts to channel (unless already there) + YouTube + Instagram Reel + Facebook."""
    if tg:
        publish.tg_video(CHANNEL, caption=p["caption"], file_id=p["file_id"])
    if DRY:
        return
    local = ROOT / p["public"]
    if not local.exists():
        publish.tg_download(p["file_id"], local)
    # YouTube API free quota = ~6 uploads/day: keep 5 for the day's best videos
    ys = ROOT / "state" / "yt.json"; yq = jload(ys, {})
    day = time.strftime("%Y-%m-%d", time.gmtime(time.time() + 19800))
    if yq.get("day") != day:
        yq = {"day": day, "n": 0}
    if yq["n"] < int(E("YT_DAILY_MAX", "5")):
        try:
            vid = publish.youtube_upload(local, p["yt_title"], p["yt_desc"], p["yt_tags"])
            if vid:
                yq["n"] += 1
                from . import growth
                growth.after_upload(vid, p["yt_title"], p.get("kind") or ("tips" if "Tips" in p["yt_title"] else "news"))
        except Exception as e:
            print("[youtube] upload failed:", e)
        jsave(ys, yq)
    publish.ig_reel(local, p["caption"])
    publish.fb_video(local, p["caption"])


def handle_approvals():
    st = jload(TGSTATE, {"offset": 0}); pend = jload(PENDING, {})
    for u in publish.tg_updates(st["offset"] + 1 if st["offset"] else 0):
        st["offset"] = u["update_id"]
        cb = u.get("callback_query")
        if not cb or str(cb["from"]["id"]) != str(OWNER):
            continue
        act, _, pid = cb.get("data", "").partition(":")
        p = pend.pop(pid, None)
        if not p:
            publish.tg_answer(cb["id"], "पहले ही हो चुका"); continue
        if act == "ok":
            publish.tg_answer(cb["id"], "Post हो रहा है ✅")
            try:
                publish_video(p); log(kind="video_posted", id=pid, title=p["yt_title"])
                publish.tg_text(OWNER, f"✅ Video post हो गया: {p['yt_title']}")
            except Exception as e:
                publish.tg_text(OWNER, f"⚠️ Video post में दिक्कत: {e}")
        else:
            publish.tg_answer(cb["id"], "Reject कर दिया ❌"); log(kind="video_rejected", id=pid)
    jsave(TGSTATE, st); jsave(PENDING, pend)


def make_video(browser, info, item):
    out = PUB / f"{item['id']}.mp4"
    video.build(browser, info, out, ROOT / "work" / item["id"])
    title = f"{info['headline']} | {item['short']} #shorts"
    desc = (f"{info.get('detail', '')}\n\n" + "\n".join(f"👉 {f['k']}: {f['v']}" for f in info.get("facts", [])) +
            f"\n\n🔗 Official notice: {item['url']}\n\nUttarakhand के हर school और university का update सबसे पहले 🔔 Subscribe करें\n"
            + " ".join(info.get("hashtags", [])))
    tags = [item["short"], "Uttarakhand news", "UK Board", "Uttarakhand university", "exam update", "result",
            "Uttarakhand Shiksha Update"] + [h.strip("#") for h in info.get("hashtags", [])]
    cap = caption_of(info, item)
    entry = {"kind": "notice", "public": f"public/{out.name}", "yt_title": title, "yt_desc": desc, "yt_tags": tags, "caption": cap}
    if AUTO_VIDEO and not DRY:
        from . import engage; cap = engage.decorate(cap)
        sent = publish.tg_video(CHANNEL, out, cap)
        entry["file_id"] = sent["video"]["file_id"] if sent else None
        publish_video(entry, tg=False)
        return
    sent = publish.tg_video(OWNER, out, "🎬 नया Video तैयार है। Post करें?\n\n" + title,
                            buttons=[{"text": "✅ Post करो", "callback_data": f"ok:{item['id']}"},
                                     {"text": "❌ मत करो", "callback_data": f"no:{item['id']}"}])
    if sent:
        entry["file_id"] = sent["video"]["file_id"]
        pend = jload(PENDING, {}); pend[item["id"]] = entry; jsave(PENDING, pend)


def watch():
    handle_approvals()
    with sync_playwright() as pw:
        browser = pw.chromium.launch(args=["--disable-dev-shm-usage"])
        page = browser.new_page(user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124 Safari/537.36")
        can_post = bool(E("TELEGRAM_BOT_TOKEN") and (OWNER or CHANNEL))
        # until a posting channel is set up, only record baselines; new notices stay unseen so none are lost
        st, items = tracker.find_new(page, commit_new=can_post)
        if not can_post:
            items = []
        tracker.save_state(st)
        page.close()
        posts = videos = pings = 0
        for item in items:
            if posts >= MAX_POSTS:
                break
            try:
                info = gemini.summarize(item)
                if not info.get("relevant"):
                    log(kind="skipped", url=item["url"], title=item["title"]); continue
                data = dict(info, short=item["short"], when=poster.today_hi(),
                            src=item["url"].split("/")[2].replace("www.", ""))
                png = PUB / f"{item['id']}.png"
                poster.render(browser, data, png)
                post_poster(png, caption_of(info, item)); posts += 1
                log(kind="poster", url=item["url"], headline=info["headline"])
                if info.get("video_worthy") and info.get("script") and videos < MAX_VIDEOS:
                    make_video(browser, info, item); videos += 1
            except Exception as e:
                traceback.print_exc()
                log(kind="error", url=item["url"], err=str(e)[:300])
                if "gemini" in str(e).lower() or "timed out" in str(e).lower():
                    tracker.unsee(item)  # try again next round
                pings += 1
                if OWNER and pings <= 2:
                    publish.tg_text(OWNER, f"⚠️ Notice process नहीं हुआ: {item['title'][:80]}\n{item['url']}\n{str(e)[:200]}")
        browser.close()
    prune_public()


def _tip_caption(tip):
    return (f"{tip['headline']} ✅\n\n" + "\n".join(f"{i+1}. {l[0]}" for i, l in enumerate(tip['list'])) +
            "\n\nSave करें और दोस्तों को भेजें 📲\n🔔 Follow: @ukshikshaupdate\n" +
            " ".join(tip.get("hashtags", ["#UttarakhandStudents", "#StudyTips"])))


def daily(slot="am"):
    """am = tips poster, pm = voiced tips Short. Fresh content from Gemini; fixed tips.json if Gemini is down."""
    if not (E("TELEGRAM_BOT_TOKEN") and CHANNEL):
        print("[daily] no posting channel set up yet, skipping"); return
    ds = ROOT / "state" / "daily.json"; st = jload(ds, {"i": 0})
    today = time.strftime("%Y-%m-%d", time.gmtime(time.time() + 19800))
    if st.get("last_" + slot) == today and not DRY:
        print(f"[daily] {slot} already posted today"); return
    heads = st.setdefault("heads", [])
    theme = gemini.TIP_THEMES[st["i"] % len(gemini.TIP_THEMES)]
    try:
        tip = gemini.fresh_tip(theme, heads, with_script=(slot == "pm"))
        assert tip.get("headline") and len(tip.get("list", [])) >= 3
    except Exception as e:
        print("[daily] gemini tip failed, using saved tips:", e)
        tips = json.loads((ROOT / "content" / "tips.json").read_text(encoding="utf-8"))
        tip = tips[st["i"] % len(tips)]
    data = dict(tip, category="tips", when=poster.today_hi(), src="Uttarakhand Shiksha Update")
    tid = f"tip_{today}_{slot}"
    png = PUB / f"{tid}.png"
    with sync_playwright() as pw:
        b = pw.chromium.launch(args=["--disable-dev-shm-usage"]); poster.render(b, data, png)
        made_video = False
        if slot == "pm" and tip.get("script"):
            try:
                info = dict(tip, short="Exam Tips", facts=[{"k": l[2] if len(l) > 2 else "✅", "v": l[0]} for l in tip["list"][:3]])
                mp4 = PUB / f"{tid}.mp4"
                video.build(b, info, mp4, ROOT / "work" / tid)
                cap = _tip_caption(tip)
                from . import engage; cap = engage.decorate(cap)
                sent = publish.tg_video(CHANNEL, mp4, cap)
                entry = {"kind": "tips", "public": f"public/{mp4.name}", "caption": cap,
                         "yt_title": f"{tip['headline']} | Exam Tips #shorts",
                         "yt_desc": cap + "\n\nUttarakhand के हर school और university का update सबसे पहले 🔔 Subscribe करें\nTelegram: t.me/ukshikshaupdate",
                         "yt_tags": ["Uttarakhand students", "UK Board", "exam tips", "study tips", "Uttarakhand Shiksha Update"] +
                                    [h.strip("#") for h in tip.get("hashtags", [])],
                         "file_id": sent["video"]["file_id"] if sent else None}
                if not DRY:
                    publish_video(entry, tg=False)
                made_video = True
            except Exception:
                traceback.print_exc()
        b.close()
    if not made_video:
        post_poster(png, _tip_caption(tip))
    st["i"] += 1; heads.append(tip["headline"]); st["heads"] = heads[-80:]
    if not DRY:
        st["last_" + slot] = today
    jsave(ds, st); log(kind="daily_tip", slot=slot, headline=tip["headline"], video=made_video)


def hourly():
    """One fresh post per hour (7 AM-10 PM IST): newest real Uttarakhand education news, else an explainer.
    Poster + voiced Short, posted everywhere that is connected."""
    if not (E("TELEGRAM_BOT_TOKEN") and CHANNEL):
        return
    hs = ROOT / "state" / "hourly.json"; st = jload(hs, {"keys": [], "heads": [], "topic": 0, "last": ""})
    now = time.gmtime(time.time() + 19800); slot = time.strftime("%Y-%m-%d %H", now)
    if st["last"] == slot or not (7 <= now.tm_hour <= 22):
        return
    info, used_topic = news.next_update(st["keys"], st["heads"], st["topic"])
    if not info:
        print("[hourly] nothing found this hour"); return
    hid = re.sub(r"[^a-z0-9-]", "", (info.get("key") or "x").lower())[:40] + time.strftime("-%m%d%H", now)
    src = info.get("source_name") or "Uttarakhand Shiksha Update"
    data = dict(info, when=poster.today_hi(), src=src, stamp="LATEST NEWS" if info.get("kind") == "news" else None)
    png = PUB / f"{hid}.png"; mp4 = PUB / f"{hid}.mp4"
    tags = " ".join(info.get("hashtags", [])[:5])
    cap = (f"{info.get('caption', info['headline'])}\n\n" + (f"🔗 Source: {src}\n\n" if info.get("kind") == "news" else "") +
           f"{tags}\n🔔 Follow: @ukshikshaupdate")
    with sync_playwright() as pw:
        b = pw.chromium.launch(args=["--disable-dev-shm-usage"])
        poster.render(b, data, png)
        made = False
        if info.get("script"):
            try:
                video.build(b, info, mp4, ROOT / "work" / hid); made = True
            except Exception:
                traceback.print_exc()
        b.close()
    post_poster(png, cap)  # every poster goes to Insta too, like Telegram
    if made:
        from . import engage; cap = engage.decorate(cap)
        sent = publish.tg_video(CHANNEL, mp4, cap)
        entry = {"kind": "tips" if info.get("kind") == "tips" else "news", "public": f"public/{mp4.name}", "caption": cap, "file_id": sent["video"]["file_id"] if sent else None,
                 "yt_title": f"{info['headline']} | {info.get('short', 'Uttarakhand')} #shorts"[:95],
                 "yt_desc": cap + "\n\nUttarakhand के हर school और university का update सबसे पहले 🔔 Subscribe करें\nTelegram: t.me/ukshikshaupdate",
                 "yt_tags": [info.get("short", ""), "Uttarakhand news", "UK Board", "Uttarakhand university", "exam update",
                             "Uttarakhand Shiksha Update"] + [h.strip("#") for h in info.get("hashtags", [])]}
        if not DRY:
            publish_video(entry, tg=False)
    st["last"] = slot; st["keys"] = (st["keys"] + [info.get("key", hid)])[-200:]
    st["heads"] = (st["heads"] + [info["headline"]])[-200:]
    if used_topic:
        st["topic"] += 1
    jsave(hs, st); log(kind="hourly", headline=info["headline"], news=info.get("kind"), video=made)


def manual():
    """Post a hand-written item from content/manual.json right now: poster + voiced video, straight to the channel."""
    m = json.loads((ROOT / "content" / "manual.json").read_text(encoding="utf-8"))
    done = jload(ROOT / "state" / "manual_done.json", [])
    if m["id"] in done:
        print("[manual] already posted:", m["id"]); return
    cap = m["caption"] + "\n\n" + " ".join(m["hashtags"]) + "\n🔔 Follow: @ukshikshaupdate"
    data = dict(m, when=poster.today_hi(), src=m["url"].split("/")[2].replace("www.", ""))
    png = PUB / f"{m['id']}.png"; mp4 = PUB / f"{m['id']}.mp4"
    with sync_playwright() as pw:
        b = pw.chromium.launch(args=["--disable-dev-shm-usage"])
        poster.render(b, data, png)
        video.build(b, m, mp4, ROOT / "work" / m["id"])
        b.close()
    target = OWNER if DRY else CHANNEL
    publish.tg_photo(target, png, cap)
    publish.tg_video(target, mp4, cap)
    if not DRY:
        done.append(m["id"]); jsave(ROOT / "state" / "manual_done.json", done)
    log(kind="manual", id=m["id"])


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "watch"
    {"watch": watch, "daily": daily, "manual": manual, "hourly": hourly}[cmd](*sys.argv[2:])
