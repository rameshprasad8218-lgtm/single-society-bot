"""Run one slot: fetch -> AI write -> render poster -> save -> (publish).

Usage: python -m bot.main [--slot 1030] [--series cricket] [--no-publish]
"""
import argparse, csv, datetime as dt, json, os, subprocess, sys
from pathlib import Path
from .config import MAX_ITEMS_TO_AI, SERIES, SLOTS
from .fetch import fetch
from .write import write
from .render import render
from . import publish as ig
from . import telegram as tg

ROOT = Path(__file__).resolve().parent.parent
STATE = ROOT / "data" / "posted.json"
LOG = ROOT / "data" / "log.csv"
IST = dt.timezone(dt.timedelta(hours=5, minutes=30))


def nearest_slot(now):
    # GitHub cron runs 40-55 min late, so round DOWN to the hour slot (nearest-slot made two
    # posts land in slot 2100 and skipped subah/neta series entirely).
    hm = now.hour * 60 + now.minute
    past = [s for s in SLOTS if int(s[:2]) * 60 + int(s[2:]) <= hm]
    return max(past) if past else min(SLOTS)


def _toks(t):
    import re
    return {w[:6] for w in re.findall(r"[a-z0-9]{5,}|[\u0900-\u097f]{4,}", t.lower())}


def same_story(title, recent):
    # same news in different words/sources (e.g. Amitabh firing story posted twice): >=2 shared long words
    t = _toks(title)
    return any(len(t & _toks(r)) >= 2 for r in recent[-40:])


def roman_dup(data, days=3):
    """cross-script dedupe: compare the new Roman headline/sub with recent log.csv headlines
    (same story arrives as Devanagari from one feed and Roman from another, e.g. Bisleri, wheelchair cricket)"""
    import csv
    try:
        rows = list(csv.reader(open(ROOT / "data" / "log.csv", encoding="utf-8")))[-45:]
    except OSError:
        return False
    new = _toks(" ".join(str(data.get(k, "")) for k in ("line1", "line2", "line3", "sub")))
    return any(len(new & _toks(r[3])) >= 2 for r in rows if len(r) > 3)


def git(*a):
    subprocess.run(["git", *a], cwd=ROOT, check=True)


def safe_push():
    """push with rebase-retry so log/poster commits are not lost on a race"""
    for _ in range(3):
        if subprocess.run(["git", "push"], cwd=ROOT).returncode == 0:
            return
        subprocess.run(["git", "pull", "--rebase", "-X", "theirs", "origin", "main"], cwd=ROOT)
    print("push failed after retries", file=sys.stderr)


def run_once():
    ap = argparse.ArgumentParser()
    ap.add_argument("--slot"); ap.add_argument("--series"); ap.add_argument("--no-publish", action="store_true")
    a = ap.parse_args()
    now = dt.datetime.now(IST)
    if now.hour < 8 and not (a.slot or a.series):
        print("Before 8 AM IST (late run from last night): skipping"); return
    slot = a.slot or nearest_slot(now)
    state = json.loads(STATE.read_text()) if STATE.exists() else {"seen": [], "recent": []}
    day = now.strftime("%Y-%m-%d")
    done = state.get("slots_done", {})
    if not a.slot and not a.series and slot in done.get(day, []):
        # GitHub cron fires only ~2x/day: when the current slot is already done, catch up the
        # latest missed slot instead of wasting the run (still max 14 slots/day, 1 post per run)
        hm = now.hour * 60 + now.minute
        missed = [s for s in SLOTS if int(s[:2]) * 60 + int(s[2:]) <= hm and s not in done.get(day, [])]
        if missed:
            slot = max(missed); print("Catch-up slot", slot)
    rot = SLOTS[slot]
    series_key = a.series or rot[now.timetuple().tm_yday % len(rot)]
    name, tag, feeds = SERIES[series_key]
    if not a.slot and slot in done.get(day, []):
        print("Slot", slot, "already posted today"); return
    items = fetch(feeds, set(state["seen"]))
    items = [i for i in items if not same_story(i["title"], state["recent"])]
    if not items and series_key != "trending":  # 4 Dec 19:21: bollywood had nothing fresh and the whole run was wasted
        print("No fresh news for", series_key, "- using trending instead")
        series_key = "trending"
        name, tag, feeds = SERIES[series_key]
        items = [i for i in fetch(feeds, set(state["seen"])) if not same_story(i["title"], state["recent"])]
    if not items:
        print("No fresh news for", series_key); return
    try:  # 8 Dec: Gemini 503 crashed the run; now just stop, next run fills the slot (catch-up mode)
        data, item = write(name, items, state["recent"])
        if not data and len(items) > MAX_ITEMS_TO_AI:  # morning slots were lost to "nothing suitable": try next batch once
            data, item = write(name, items[MAX_ITEMS_TO_AI:], state["recent"])
    except RuntimeError as e:
        print("AI unavailable, slot left for next run:", e); return
    if not data:
        print("AI skipped: nothing suitable"); return
    if roman_dup(data):
        print("Skipped: same story as a recent post (Roman headline match)"); return
    if not data.get("serious") and not data.get("tag"):
        data["tag"] = tag

    out = ROOT / "posters" / day
    out.mkdir(parents=True, exist_ok=True)
    stem = f"{now.strftime('%H%M')}_{series_key}"
    png = out / f"{stem}.png"
    render(data, str(png))
    caption = data["caption"].strip() + "\n\n" + " ".join(data["hashtags"])
    (out / f"{stem}.txt").write_text(caption + f"\n\nNews link: {item['link']}\n", encoding="utf-8")
    (out / f"{stem}.json").write_text(json.dumps({"data": data, "item": item}, ensure_ascii=False, indent=1), encoding="utf-8")

    state["seen"] = (state["seen"] + [item["link"], item["title"].lower()[:60]])[-600:]
    state["recent"] = (state["recent"] + [item["title"]])[-40:]
    state["slots_done"] = {day: done.get(day, []) + [slot]}
    STATE.parent.mkdir(exist_ok=True)
    STATE.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")

    media_id, status = "", "saved"
    in_ci = os.getenv("GITHUB_ACTIONS") == "true"
    if in_ci:
        git("add", "-A"); git("commit", "-m", f"poster {day} {stem}"); safe_push()
    if ig.ready() and not a.no_publish:
        repo = os.environ.get("GITHUB_REPOSITORY")
        url = f"https://raw.githubusercontent.com/{repo}/main/posters/{day}/{stem}.png"
        try:
            media_id = ig.publish(url, caption); status = "posted"
        except Exception as e:
            status = f"publish_failed: {e}"[:200]
            print(status, file=sys.stderr)

    hook = os.getenv("MAKE_WEBHOOK_URL")
    if hook and not a.no_publish and status != "posted":
        import requests
        repo = os.environ.get("GITHUB_REPOSITORY")
        url = f"https://raw.githubusercontent.com/{repo}/main/posters/{day}/{stem}.png"
        try:
            r = requests.post(hook, json={"image_url": url, "caption": caption, "series": series_key}, timeout=60)
            status = "sent_to_make" if r.ok else f"make_failed_{r.status_code}"
        except Exception as e:
            status = f"make_failed: {e}"[:120]

    if tg.ready():
        try:
            tg.send(str(png), caption); status += "+telegram"
        except Exception as e:
            status += f"+telegram_failed: {e}"[:120]
            print(status, file=sys.stderr)

    new = not LOG.exists()
    with LOG.open("a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if new:
            w.writerow(["time_ist", "series", "serious", "headline", "source", "media_id", "status"])
        w.writerow([now.strftime("%Y-%m-%d %H:%M"), series_key, data.get("serious", False),
                    f"{data.get('line1','')} {data.get('line2','')} {data.get('line3','')}", item["source"], media_id, status])
    if in_ci:
        git("add", "-A"); git("commit", "-m", f"log {stem} {status}"); safe_push()
    print(status, png)




def _n_done():
    try:
        return sum(len(v) for v in json.loads(STATE.read_text()).get("slots_done", {}).values())
    except Exception:
        return 0


def main():
    # GitHub cron fires only ~2-3x/day: make up to 3 posts per run (current slot, then missed ones).
    # Total still capped at 14/day by SLOTS (Make.com budget: <=15 posts/day).
    manual = any(x in sys.argv for x in ("--slot", "--series"))
    for _ in range(1 if manual else 3):
        before = _n_done()
        run_once()
        if _n_done() == before:
            break


if __name__ == "__main__":
    main()
