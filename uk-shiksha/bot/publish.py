"""Posting. Each platform runs only if its keys are present in GitHub Secrets.
Telegram   : TELEGRAM_BOT_TOKEN, TELEGRAM_CHANNEL (e.g. @ukshikshaupdate), TELEGRAM_OWNER_CHAT (your own chat id)
YouTube    : YT_CLIENT_ID, YT_CLIENT_SECRET, YT_REFRESH_TOKEN
Instagram  : UPLIKA_API_KEY (via Uplika, preferred) or IG_USER_ID, META_TOKEN      Facebook Page: FB_PAGE_ID, FB_PAGE_TOKEN
Public file links for Instagram/Facebook come from this repo's public/ folder (repo must be public)."""
import json, os, time
from pathlib import Path

import requests

E = os.getenv
G = "https://graph.facebook.com/v21.0"


def public_url(path):
    repo = E("GITHUB_REPOSITORY", "")
    rel = Path(path).as_posix().split("public/", 1)[-1]
    return f"https://raw.githubusercontent.com/{repo}/main/{E('PUBLIC_PREFIX', '')}public/{rel}"


# ---------------- Telegram ----------------
def _tg(method, files=None, **data):
    tok = E("TELEGRAM_BOT_TOKEN")
    if not tok:
        return None
    r = requests.post(f"https://api.telegram.org/bot{tok}/{method}", data=data, files=files, timeout=180)
    j = r.json()
    if not j.get("ok"):
        print(f"[telegram] {method} failed: {j}")
    return j.get("result")


def tg_photo(chat, path, caption):
    with open(path, "rb") as f:
        return _tg("sendPhoto", files={"photo": f}, chat_id=chat, caption=caption[:1020])


def tg_video(chat, path=None, caption="", file_id=None, buttons=None):
    data = dict(chat_id=chat, caption=caption[:1020], supports_streaming="true")
    if buttons:
        data["reply_markup"] = json.dumps({"inline_keyboard": [buttons]})
    if file_id:
        return _tg("sendVideo", video=file_id, **data)
    with open(path, "rb") as f:
        return _tg("sendVideo", files={"video": f}, **data)


def tg_text(chat, text):
    return _tg("sendMessage", chat_id=chat, text=text[:4000], disable_web_page_preview="true")


def tg_updates(offset):
    return _tg("getUpdates", offset=offset, timeout=0, allowed_updates=json.dumps(["callback_query"])) or []


def tg_answer(cb_id, text):
    _tg("answerCallbackQuery", callback_query_id=cb_id, text=text)


def tg_download(file_id, dest):
    tok = E("TELEGRAM_BOT_TOKEN")
    info = _tg("getFile", file_id=file_id)
    r = requests.get(f"https://api.telegram.org/file/bot{tok}/{info['file_path']}", timeout=300)
    Path(dest).write_bytes(r.content)
    return dest


# ---------------- YouTube ----------------
def youtube_upload(path, title, description, tags):
    if not (E("YT_CLIENT_ID") and E("YT_CLIENT_SECRET") and E("YT_REFRESH_TOKEN")):
        return None
    tok = requests.post("https://oauth2.googleapis.com/token", data={
        "client_id": E("YT_CLIENT_ID"), "client_secret": E("YT_CLIENT_SECRET"),
        "refresh_token": E("YT_REFRESH_TOKEN"), "grant_type": "refresh_token"}, timeout=60).json()["access_token"]
    meta = {"snippet": {"title": title[:95], "description": description[:4800], "tags": tags[:15],
                        "categoryId": "27", "defaultLanguage": "hi", "defaultAudioLanguage": "hi"},
            "status": {"privacyStatus": E("YT_PRIVACY", "public"), "selfDeclaredMadeForKids": False}}
    r = requests.post("https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status",
                      headers={"Authorization": f"Bearer {tok}", "Content-Type": "application/json",
                               "X-Upload-Content-Type": "video/mp4"}, data=json.dumps(meta), timeout=60)
    up = requests.put(r.headers["Location"], data=open(path, "rb"), timeout=600,
                      headers={"Authorization": f"Bearer {tok}", "Content-Type": "video/mp4"})
    vid = up.json().get("id")
    print(f"[youtube] uploaded {vid}")
    return vid


# ---------------- Instagram via Uplika (REST API) ----------------
U = "https://api.uplika.com/v1"


def _uh():
    return {"authorization": f"Bearer {E('UPLIKA_API_KEY')}", "content-type": "application/json"}


def _uplika_account(platform="instagram"):
    r = requests.get(f"{U}/accounts", headers=_uh(), timeout=30).json()
    items = r.get("data") or r.get("accounts") or (r if isinstance(r, list) else [])
    for a in items:
        if (a.get("platform") or a.get("channel")) == platform:
            return a.get("id")
    print("[uplika] no instagram account:", str(r)[:300])


def _uplika_media(path, ctype):
    path = Path(path); size = path.stat().st_size
    r = requests.post(f"{U}/media/presign", headers=_uh(), timeout=60, json={
        "fileName": path.name, "contentType": ctype, "bytes": size, "aiGenerated": True}).json()
    if "uploadUrl" not in r:
        print("[uplika] presign:", str(r)[:300]); return None
    with open(path, "rb") as f:
        requests.put(r["uploadUrl"], data=f, headers={"content-type": r.get("contentType", ctype)}, timeout=600).raise_for_status()
    c = requests.post(f"{U}/media/{r['id']}/complete", headers=_uh(), timeout=120)
    if c.status_code >= 300:
        print("[uplika] complete:", c.text[:300]); return None
    return r["id"]


def _ig_cap_ok():
    """Instagram allows ~50 API posts/day; keep 45 so nothing gets blocked."""
    f = Path(__file__).resolve().parents[1] / "state" / "ig.json"
    day = time.strftime("%Y-%m-%d", time.gmtime(time.time() + 19800))
    try:
        st = json.loads(f.read_text())
    except Exception:
        st = {}
    if st.get("day") != day:
        st = {"day": day, "n": 0}
    if st["n"] >= int(E("IG_DAILY_MAX", "45")):
        print("[uplika] daily Instagram cap reached"); return False
    st["n"] += 1; f.parent.mkdir(exist_ok=True); f.write_text(json.dumps(st))
    return True


def uplika_post(path, caption, ctype):
    if not _ig_cap_ok():
        return None
    acc = E("UPLIKA_IG_ACCOUNT") or _uplika_account()
    if not acc:
        return None
    mid = _uplika_media(path, ctype)
    if not mid:
        return None
    r = requests.post(f"{U}/posts", headers={**_uh(), "Idempotency-Key": f"uks-{Path(path).name}"}, timeout=120,
                      json={"content": caption[:2150], "accountIds": [acc], "mediaIds": [mid], "wait": True})
    print(f"[uplika] {r.status_code} {r.text[:300]}")
    return r.status_code < 300


# ---------------- Instagram ----------------
def _ig_publish(creation):
    for _ in range(30):
        st = requests.get(f"{G}/{creation}", params={"fields": "status_code", "access_token": E("META_TOKEN")}, timeout=30).json()
        if st.get("status_code") == "FINISHED":
            break
        if st.get("status_code") == "ERROR":
            print(f"[instagram] processing error {st}"); return None
        time.sleep(10)
    r = requests.post(f"{G}/{E('IG_USER_ID')}/media_publish",
                      data={"creation_id": creation, "access_token": E("META_TOKEN")}, timeout=60).json()
    print(f"[instagram] {r}")
    return r.get("id")


def ig_image(path, caption):
    if E("UPLIKA_API_KEY"):
        try:
            return uplika_post(path, caption, "image/png" if str(path).endswith(".png") else "image/jpeg")
        except Exception as e:
            print("[uplika] image failed:", e); return None
    if not (E("IG_USER_ID") and E("META_TOKEN")):
        return None
    r = requests.post(f"{G}/{E('IG_USER_ID')}/media", data={
        "image_url": public_url(path), "caption": caption, "access_token": E("META_TOKEN")}, timeout=60).json()
    return _ig_publish(r["id"]) if "id" in r else print(f"[instagram] {r}")


def ig_reel(path, caption):
    if E("UPLIKA_API_KEY"):
        try:
            return uplika_post(path, caption, "video/mp4")
        except Exception as e:
            print("[uplika] reel failed:", e); return None
    if not (E("IG_USER_ID") and E("META_TOKEN")):
        return None
    r = requests.post(f"{G}/{E('IG_USER_ID')}/media", data={
        "media_type": "REELS", "video_url": public_url(path), "caption": caption,
        "share_to_feed": "true", "access_token": E("META_TOKEN")}, timeout=60).json()
    return _ig_publish(r["id"]) if "id" in r else print(f"[instagram] {r}")


# ---------------- Facebook Page ----------------
def fb_photo(path, caption):
    if not (E("FB_PAGE_ID") and E("FB_PAGE_TOKEN")):
        return None
    r = requests.post(f"{G}/{E('FB_PAGE_ID')}/photos", data={
        "url": public_url(path), "caption": caption, "access_token": E("FB_PAGE_TOKEN")}, timeout=60).json()
    print(f"[facebook] {r}"); return r.get("id")


def fb_video(path, caption):
    if not (E("FB_PAGE_ID") and E("FB_PAGE_TOKEN")):
        return None
    r = requests.post(f"{G}/{E('FB_PAGE_ID')}/videos", data={
        "file_url": public_url(path), "description": caption, "access_token": E("FB_PAGE_TOKEN")}, timeout=120).json()
    print(f"[facebook] {r}"); return r.get("id")
