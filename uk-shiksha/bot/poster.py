"""Renders a poster PNG (1080x1350) from the HTML template in a headless browser."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TPL = (ROOT / "templates" / "poster.html").as_uri()

MONTHS = ["जनवरी", "फरवरी", "मार्च", "अप्रैल", "मई", "जून", "जुलाई", "अगस्त", "सितंबर", "अक्टूबर", "नवंबर", "दिसंबर"]


def today_hi():
    import datetime as dt
    d = dt.datetime.utcnow() + dt.timedelta(hours=5, minutes=30)
    return f"{d.day} {MONTHS[d.month - 1]} {d.year}"


def render(browser, data, out_path):
    page = browser.new_page(viewport={"width": 1080, "height": 1350})
    page.add_init_script("window.POSTER = " + json.dumps(data, ensure_ascii=False))
    page.goto(TPL)
    page.wait_for_function("document.title==='READY'", timeout=30000)
    page.wait_for_timeout(300)
    page.screenshot(path=str(out_path))
    page.close()
    return out_path
