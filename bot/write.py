import difflib, json, os, re, time, requests
from .config import GEMINI_MODEL, MAX_ITEMS_TO_AI, PAGE_HASHTAG

PROMPT = """Tum "Single Society" naam ke Instagram news page ke head writer ho.
Page ka style: har khabar funny aur ekdum aasan Hinglish (Roman Hindi) mein, taaki 10 second mein samajh aa jaye.
Series: {series}

Neeche aaj ki khabrein hain (title, source, summary). Inme se SIRF EK chuno jo:
- India mein sabse zyada log share karenge (paisa, students, cricket, filmein, desh ki badi khabar)
- Pichhli posts se alag ho: {recent}

KADE NIYAM:
1. Sirf wahi facts aur numbers likho jo neeche diye text mein hain. Koi number apne se mat banao.
2. Maut, hadsa, aatank, aparadh, aapda, beemari -> "serious": true, aur koi mazaak nahi (chat aur joke khaali chhodo).
3. Dharm, jaati, aurat, kisi neta/celebrity par personal mazaak kabhi nahi. Mazaak sirf situation par.
3k. Caste, jati, aarakshan (SC/ST/OBC/EWS) ki khabar par poster mat banao; skip karo. "Khadi desh" nahi, hamesha "Gulf desh" likho.
3i. chat, asar aur caption mein bhagwan, puja, prarthana, mannat ya shukrana jaisi dharmik baat mat likho (exam/result posts mein bhi nahi). Mazaak padhai, phone, mummy-beta wali situation par rakho.
3c. Shabd galat mat badlo: "tareef" (praise) ka matlab tariff NAHI hai, aur "tariff" ka matlab tareef nahi. Headline mein sirf wahi likho jo news kehti hai (jaise Trump ne India ki TAREEF ki, tariff nahi lagaya). Agar headline se khabar ka matlab ulta ho sakta hai, to skip karo.
3d. Team ka sahi naam: agar match India A / U19 / women / emerging / junior team ka hai to headline aur caption mein wahi likho (jaise "INDIA A"), kabhi sirf "TEAM INDIA" mat likho. Result ulta ya bada mat dikhao (A-team ki haar != Team India out). Stats tile mein "khabar aayi" jaisa filler mat likho, sirf asli number/fact.
3e. Neta Ji Ki Baatein sirf rajneeti/sarkar/neta ki khabar par banao; share market ya cricket jaisi khabar neta slot mein ho to skip karo.
3f. Health-scare khabar (cancer, zehar, "jaanch mein fail" etc.) mein jokes/chat nahi, serious=true rakho, sirf source ke confirmed fact likho; "2 BAAR" jaise number tabhi jab source mein ho, warna stat badlo.
3h. Do mashhoor logon ke rishte, jhagde ya dosti wali khabar mein chat/asar mein un par koi tana ya joke nahi (jaise "purani baatein bhool gaye", "sorry bolne ka time"). Joke sirf aam aadmi ki situation par; warna chat khaali chhodo. "Paas" students ke liye "safal" likho, "kulpati" jaisa galat shabd kabhi nahi.
3b. Serious post (maut/hadsa/aatank): caption mein "like banta hai", emoji-bhari hype ya engagement-bait nahi; sirf shant, izzat wali line. Masjid/mandir/church jaisi dharmik jagah ka naam mat likho. Har shabd ki spelling dobara check karo (jaise "lashkar", "masjid").
3j. Anumaan ko ho chuka fact mat banao: news mein "tootenge", "ho sakta hai", "ummeed", "taiyari" likha ho to headline/sub/caption mein bhi "tod sakti hai", "ho sakta hai" likho, "tod diye" ya "ho gaya" nahi.
3l. Headline hook ho, seedha English elaan nahi: "TRAILER READY TO RELEASE" ke bajaye "BHANSALI KA / TRAILER / AANE WALA HAI" jaisa bolchaal Hinglish, jisme pehli line mein naam ya paisa/exam wali baat ho. "asar" mein bhi anumaan ko pakka fact mat banao ("lambi line lagegi" nahi, "line lag sakti hai").
4. Politics mein kisi party ka paksh mat lo.
4b. Dharm se judi vivad wali khabar (mandir, masjid, church, dargah, deepam, namaz, Hindu-Muslim) bilkul mat chuno, rajneeti slot mein bhi nahi.
3g. Rape/gangrape/yaun hinsa, mahilaon ya bachchon par aparaadh wali khabar par poster BILKUL mat banao (skip karo), chahe serious=true hi kyun na ho. "FIR" ka matlab police case hai, "phir" nahi: headline mein "FIR HUI MEHENGI" jaisa ulta-seedha shabd-khel mat karo.
5. Agar koi bhi khabar inme fit na ho to {{"skip": true}} do.
6. SAARA text (line1, line2, line3, sub, stats, chat, asar) sirf Roman Hinglish (English letters) mein likho. Devanagari ya Gurmukhi/Punjabi akshar kabhi nahi, aur ek line mein do script mix mat karo.
7. Wahi film/insaan/ghatna dobara mat chuno jo pichhli posts mein aa chuki hai (naam ya topic same ho to alag khabar lo).
8. Stats mein sirf asli number/tareekh jo text mein hai ("9ve din" jaisa filler ya "Kiya naya record" jaisa khaali matlab nahi). Number na ho to stats khaali [] chhodo. Ek khabar mein dusri khabar ka number ya aarop kabhi mat jodo.
8b. chat, asar aur caption mein bhi koi aisa number ya fact mat likho jo text mein nahi (jaise ball ka wajan, speed, record). Chot/beemari (concussion, sar dard) par joke nahi. Headline ki spelling check karo ("GUSSA", "GUFFA" nahi). Headline ka teeno hissa milkar ek saaf, sahi matlab wala vakya bane. Caption mein sirf EK CTA.
9. Caption ka aakhri sawaal aisa ho ki log share/save karein ya dost ko tag karein. CTA har baar alag likho (sirf "tag karo" baar-baar nahi): "Save kar lo, baad mein kaam aayega", "Story pe share karo", "Comment mein batao: aapki ray?", ya "Dost ko tag karo jo...". Paisa/exam/job posts par "Save kar lo" best hai (saves reach badhate hain).

Sirf yeh JSON do:
{{
 "pick": <chuni khabar ka index number>,
 "source_title": "<chuni khabar ka title, jaisa neeche likha hai waisa hi copy karo (isme script mat badlo)>",
 "serious": false,
 "tag": "<2-3 shabd, CAPS, jaise DOODH MEHENGA>",
 "line1": "<headline ka chhota hissa, max 22 akshar>",
 "line2": "<sabse bada punch, CAPS, max 12 akshar>",
 "line3": "<headline ka ant, CAPS, max 18 akshar>",
 "sub": "<ek line mein asli khabar, max 60 akshar>",
 "stats": [{{"n": "<number ya chhota fact, max 7 akshar>", "t": "<matlab, max 22 akshar>"}}],  // 0 se 4, sirf text mein diye facts
 "chat": [{{"who": "<BETA/MUMMY/STUDENT/BOSS etc>", "say": "<max 48 akshar>"}}, {{"who": "...", "say": "..."}}],
 "asar_label": "TUMPE ASAR",
 "asar": "<aam aadmi par asar ya funny takeaway, max 52 akshar>",
 "icon": "<ek: milk, money, cricket, film, exam, mic, city, fuel, phone, plane, alert>",
 "caption": "<Instagram caption: hook line, 3-5 emoji bullets mein facts, ek funny line, ek sawaal jisse log comment/tag karein>",
 "hashtags": ["<5 hashtags, aakhri {page_tag} ho>"]
}}

KHABREIN:
{items}
"""

# religious disputes must never reach a humour poster (13:21 on 26 Nov: Deepam vivad went out with jokes)
RELIGION = re.compile(
    r"\b(mandir|masjid|mosque|temple|church|dargah|gurudwara|gurdwara|namaz|deepam|hindu|hinduon|muslim|musalman|"
    r"dharm parishad|dharmik vivad)\b|मंदिर|मस्जिद|दरगाह|गुरुद्वारा|नमाज|हिंदू|हिन्दू|मुस्लिम", re.I)


# caste / reservation stories are too sensitive for jokes (21:33 on 9 Dec: SC/ST/OBC vs EWS quota went out with jokes)
CASTE = re.compile(
    r"\b(obc|dalit|jati|jaati|caste|aarakshan|arakshan|reservation|anarakshit|anarshit|ews)\b|आरक्षण|दलित|जाति|ईडब्ल्यूएस", re.I)


FIR_AS_PHIR = re.compile(r"\bfir\b(?=\s+(?:se\b|meh[ae]?ng|mehng|mahang|sast|hui\s+meh|badh))", re.I)


def pick_item(data, items):
    """the model sometimes returns a wrong "pick" index (poster about one story, source/link of another):
    trust the copied title over the index; return None if nothing matches."""
    want = str(data.get("source_title") or "").strip().lower()
    if not want:
        return None
    score, item = max(
        ((difflib.SequenceMatcher(None, want, it["title"].lower(), autojunk=False).ratio(), it) for it in items),
        key=lambda x: x[0])
    return item if score >= 0.6 else None


def supported(value, source):
    """True if every number in a stat tile also appears in the picked news text (blocks invented "10s")."""
    norm = lambda t: str(t or "").translate(str.maketrans("०१२३४५६७८९", "0123456789")).replace(",", "")
    num = r"\d+(?:\.\d+)?"
    have = set(re.findall(num, norm(source)))
    # "40,000" is fine when the headline says "40 हजार" (same for lakh / crore zeros)
    return all(n in have or any(n.endswith(z) and n[:-len(z)] in have for z in ("000", "00000", "0000000"))
               for n in re.findall(num, norm(value)))


def invented(text, news):
    """True if the text has a number the news does not (30 Nov: "170 gram", "150 kmph" in chat/caption).
    Names like T20 / G20 are not counted."""
    return not supported(re.sub(r"\b[A-Za-z]+-?\d+\b", "", str(text or "")), news)


def parse_reply(text):
    """first JSON object in the reply (30 Nov 18:44: broken JSON crashed the whole slot)"""
    data = json.JSONDecoder().raw_decode(text[text.index("{"):])[0]
    if not isinstance(data, dict):
        raise ValueError("reply is not a JSON object")
    return data


def write(series_name, items, recent_titles):
    key = os.environ["GEMINI_API_KEY"]
    items = items[:MAX_ITEMS_TO_AI]
    listing = "\n".join(
        f"[{i}] {it['title']} | {it['source']} | {it['summary']}" for i, it in enumerate(items)
    )
    prompt = PROMPT.format(
        series=series_name,
        recent="; ".join(recent_titles[-15:]) or "koi nahi",
        page_tag=PAGE_HASHTAG,
        items=listing,
    )
    body = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.9, "responseMimeType": "application/json"},
    }
    data, last_err = None, None
    # 8 Dec: two runs crashed on Gemini 503 (overloaded) -> every slot of that run was lost.
    # More free fallback models (404 = unknown name, skipped) and a longer wait between tries.
    # 10 Dec: gemini-2.5-flash-lite returned 404 (retired) and the catch-up slot was lost.
    models = list(dict.fromkeys([GEMINI_MODEL, "gemini-flash-latest", "gemini-flash-lite-latest",
                                 "gemini-3.5-flash", "gemini-3.5-flash-lite"]))
    for model in models:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
        for attempt in range(3):
            try:
                r = requests.post(url, params={"key": key}, json=body, timeout=240)
                if r.status_code in (404, 400):
                    last_err = f"{model}: {r.status_code} {r.text[:200]}"; print("AI model failed:", last_err); break
                r.raise_for_status()
                data = parse_reply(r.json()["candidates"][0]["content"]["parts"][-1]["text"])
                print("AI model used:", model)
                break
            except Exception as e:
                last_err = f"{model}: {e}".replace(key, "***")  # HTTP errors carry the key in the URL
                print("AI model failed:", last_err[:200])
                if attempt < 2:
                    time.sleep(15 * (attempt + 1))  # max ~45s wait per model (job limit is 15 min)
        if data is not None:
            break
    if data is None:
        raise RuntimeError(f"Gemini failed: {last_err}")
    if data.get("skip"):
        return None, None
    blob = json.dumps({k: data.get(k) for k in ("line1", "line2", "line3", "sub", "stats", "chat", "asar")}, ensure_ascii=False)
    if any("\u0900" <= ch <= "\u097f" or "\u0a00" <= ch <= "\u0a7f" for ch in blob):  # Devanagari/Gurmukhi glitch: font renders badly, Roman only
        print("AI output had Devanagari/Gurmukhi text: skipping slot"); return None, None
    item = pick_item(data, items)
    if item is None:
        print("AI source_title matches no news item: skipping slot"); return None, None
    check = json.dumps({k: data.get(k) for k in ("tag", "line1", "line2", "line3", "sub", "stats", "chat", "asar", "caption")},
                       ensure_ascii=False) + " " + item["title"]
    if RELIGION.search(check):
        print("Religion-related story: skipping slot"); return None, None
    if CASTE.search(check):
        print("Caste/reservation story: skipping slot"); return None, None
    for k in ("line1", "line2", "line3"):  # fix mixed-case glitches like "HAari"
        if isinstance(data.get(k), str) and any(c.islower() for c in data[k]) and any(c.isupper() for c in data[k][1:]):
            data[k] = data[k].upper()
    for k in ("line1", "line2", "line3", "sub", "asar", "caption"):  # "phir" (again) spelled "FIR" reads as a police case
        if isinstance(data.get(k), str):
            data[k] = FIR_AS_PHIR.sub(lambda m: "PHIR" if m.group().isupper() else "Phir" if m.group()[0].isupper() else "phir", data[k])
    news = f"{item['title']} {item['summary']}"
    data["stats"] = [s for s in (data.get("stats") or []) if isinstance(s, dict) and supported(s.get("n"), news)][:4]
    fixed = []  # chat bubbles must have a "say" text (model sometimes uses "study"/"text" -> empty bubble)
    for c in (data.get("chat") or []):
        if isinstance(c, dict):
            say = c.get("say") or c.get("study") or c.get("text") or c.get("msg")
            if say:
                fixed.append({"who": c.get("who") or "FRIEND", "say": str(say)})
    data["chat"] = fixed[:2]
    if any(invented(c["say"], news) for c in data["chat"]):
        data["chat"] = []
    if invented(data.get("asar"), news):
        data["asar"] = ""
    tags = [t if t.startswith("#") else "#" + t for t in data.get("hashtags", [])][:5]
    if PAGE_HASHTAG not in tags:
        tags = tags[:4] + [PAGE_HASHTAG]
    data["hashtags"] = tags
    # model sometimes writes hashtags inside the caption too, and main.py appends them again (10 tags): drop those
    data["caption"] = re.sub(r"[ \t]*(?<!\w)#\w+", "", str(data.get("caption") or "")).strip()
    data["caption"] = "\n".join(l for l in data["caption"].split("\n") if not invented(l, news)).strip() or str(data.get("sub") or "")
    data["source_text"] = f"Source: {item['source'] or 'Google News'}"
    return data, item
