"""Always-on runner for GitHub Actions (GitHub's own cron often skips runs).
One job runs ~5h40m: checks notices every 30 min, posts the daily tip once a day after 8:30 IST,
saves state to the repo after every round, then starts the next runner job itself."""
import os, subprocess, time, traceback

import requests

from . import engage, growth, main

LIMIT = float(os.getenv("RUNNER_HOURS", "5.6")) * 3600
EVERY = int(os.getenv("RUNNER_EVERY_MIN", "30")) * 60
START = time.time()


def ist_now():
    return time.gmtime(time.time() + 19800)


def save(msg):
    def sh(*a):
        r = subprocess.run(a, cwd=main.ROOT.parent, capture_output=True, text=True)
        if r.returncode:
            print("[runner]", " ".join(a[:3]), "->", r.returncode, (r.stdout + r.stderr)[-400:])
        return r
    sh("git", "add", "-A", "uk-shiksha/state", "uk-shiksha/public", "nrc/state", "nrc/public")
    if sh("git", "diff", "--cached", "--quiet").returncode == 0:
        print("[runner] nothing to save"); return
    if sh("git", "commit", "-qm", msg).returncode != 0:
        return
    for _ in range(5):
        if sh("git", "pull", "--rebase", "-X", "theirs", "-q", "origin", "main").returncode != 0:
            sh("git", "rebase", "--abort")
        if sh("git", "push", "-q", "origin", "HEAD:main").returncode == 0:
            print("[runner] saved"); return
        time.sleep(5)


def next_runner():
    repo, tok = os.getenv("GITHUB_REPOSITORY"), os.getenv("GITHUB_TOKEN")
    if not (repo and tok):
        return
    r = requests.post(f"https://api.github.com/repos/{repo}/actions/workflows/uks-runner.yml/dispatches",
                      headers={"Authorization": f"Bearer {tok}", "Accept": "application/vnd.github+json"},
                      json={"ref": "main"}, timeout=30)
    print("[runner] next runner:", r.status_code, r.text[:200])


def _nrc_tick():
    """Narayan Road Carriers: one pan-India trucker news poster every 30 minutes (Insta + FB)."""
    import sys
    sys.path.insert(0, str(main.ROOT.parent / "nrc"))
    from nrcbot import posters
    posters.tick()


def main_loop():
    while True:
        t0 = time.time()
        hm = (ist_now().tm_hour, ist_now().tm_min)
        jobs = [("watch", main.watch, ())]
        if hm >= (8, 30):
            jobs.append(("daily am", main.daily, ("am",)))
        if hm >= (18, 30):
            jobs.append(("daily pm", main.daily, ("pm",)))
        jobs.append(("hourly", main.hourly, ()))
        jobs.append(("engage", engage.tick, ()))
        jobs.insert(0, ("truck posters", _nrc_tick, ()))
        jobs.append(("growth", growth.tick, ()))
        for name, fn, args in jobs:
            try:
                fn(*args)
            except Exception:
                traceback.print_exc()
        save("uk-shiksha runner " + time.strftime("%F_%H%M", ist_now()))
        if time.time() - START + EVERY > LIMIT:
            break
        time.sleep(max(60, EVERY - (time.time() - t0)))
    next_runner()


if __name__ == "__main__":
    main_loop()
