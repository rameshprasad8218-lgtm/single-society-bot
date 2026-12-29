"""Finds NEW notices on official pages. First time a source is seen, every existing link is
recorded as already-seen and nothing is posted, so old notices never go out."""
import hashlib, json, re, time
from pathlib import Path
from urllib.parse import urljoin, urlparse

import yaml

ROOT = Path(__file__).resolve().parent.parent
STATE = ROOT / "state" / "seen.json"
NOTICE_WORDS = re.compile(
    r"notice|notification|circular|result|exam|date ?sheet|time ?table|schedule|admit|admission|"
    r"form|last date|scholarship|counsel|entrance|semester|press|सूचना|परीक्षा|परिणाम|प्रवेश|"
    r"समय ?सारणी|अधिसूचना|विज्ञप्ति|छात्रवृत्ति", re.I)
SKIP_WORDS = re.compile(r"tender|quotation|rti|recruitment of|faculty position|e-?procurement|"
                        r"login|privacy|sitemap|facebook|twitter|instagram|youtube|whatsapp", re.I)


def load_sources():
    return yaml.safe_load((ROOT / "sources.yaml").read_text(encoding="utf-8"))["sources"]


def load_state():
    if STATE.exists():
        return json.loads(STATE.read_text(encoding="utf-8"))
    return {"sources": {}, "items": {}}


def save_state(st):
    STATE.parent.mkdir(exist_ok=True)
    # keep the seen list bounded per source
    for sid, keys in st["sources"].items():
        st["sources"][sid] = keys[-3000:]
    STATE.write_text(json.dumps(st, ensure_ascii=False, indent=1), encoding="utf-8")


def key_of(href):
    u = href.strip()
    if "X-Amz-" in u or "amazonaws.com" in u:
        u = u.split("?", 1)[0]  # signed links get a new query every visit
    return hashlib.sha1(u.encode()).hexdigest()[:16]


def unsee(item):
    """Put a notice back so the next round tries it again (e.g. AI was down)."""
    st = load_state(); keys = st["sources"].get(item["source"], [])
    if item["id"] in keys:
        keys.remove(item["id"]); save_state(st)


def collect_links(page, src):
    page.goto(src["url"], wait_until="domcontentloaded", timeout=60000)
    try:
        page.wait_for_load_state("networkidle", timeout=20000)
    except Exception:
        pass
    time.sleep(2)
    raw = page.eval_on_selector_all(
        "a[href]", "els => els.map(e => [e.getAttribute('href'), (e.innerText||e.title||'').trim()])")
    host = urlparse(src["url"]).netloc.replace("www.", "")
    out, seen = [], set()
    for href, text in raw:
        if not href or href.startswith(("javascript:", "mailto:", "tel:", "#")):
            continue
        url = urljoin(page.url, href)
        text = re.sub(r"\s+", " ", text or "").strip()
        is_pdf = ".pdf" in url.lower()
        same_site = host in urlparse(url).netloc
        if not (is_pdf or (same_site and NOTICE_WORDS.search(text + " " + url))):
            continue
        if SKIP_WORDS.search(text + " " + url) or len(text) < 4 and not is_pdf:
            continue
        if url in seen:
            continue
        seen.add(url)
        out.append({"url": url, "title": text[:300], "pdf": is_pdf})
    return out


def find_new(page, max_per_source=5, commit_new=True):
    """Returns list of new notice dicts. Updates state in place (caller saves)."""
    st = load_state()
    new_items = []
    for src in load_sources():
        try:
            links = collect_links(page, src)
        except Exception as e:  # site down / blocked: skip this round
            print(f"[tracker] {src['id']} failed: {e}")
            continue
        known = set(st["sources"].get(src["id"], []))
        first_time = src["id"] not in st["sources"]
        fresh = [l for l in links if key_of(l["url"]) not in known]
        st["sources"].setdefault(src["id"], [])
        if first_time or commit_new:
            for l in fresh:
                st["sources"][src["id"]].append(key_of(l["url"]))
        if first_time:
            print(f"[tracker] {src['id']}: baseline {len(links)} links recorded, nothing posted")
            continue
        print(f"[tracker] {src['id']}: {len(fresh)} new")
        for l in fresh[:max_per_source]:
            item = dict(l, source=src["id"], source_name=src["name"], short=src["short"],
                        audience=src["audience"], found=time.strftime("%Y-%m-%d %H:%M"),
                        id=key_of(l["url"]))
            new_items.append(item)
    return st, new_items
