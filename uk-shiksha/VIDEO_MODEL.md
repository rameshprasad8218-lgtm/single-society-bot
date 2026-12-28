# Papercut Video Model (templates/video.html)

Har badi khabar ke liye 1080x1920, 30fps ka Short. Lambai voice ke hisaab se 20-35 second.

**Look:** kaagaz ki grain wala background, kaagaz se kate pahaad (2 parat, dheere khiskte), dedaar ke ped, udte baadal aur suraj. Har cheez pe kaagaz jaisi parchhai. Rang khabar ke type se badalte hain (result peela, exam date neela, last date laal...).

**Characters:** Bittu (pahadi topi) aur Pari (chotiyan), `templates/chars.js` mein. Pose: cheer, present, shock. Haath hamesha khule panje, koi ungli wala ishara nahi. Muh awaaz ke saath khulta-band hota hai (lip-sync).

**Scenes (voice ki har line = ek scene):**
1. **Hook:** caution tape ("LAST DATE", "RESULT OUT") slide hoke aati hai, heading ke shabd ek-ek karke uchhal ke aate hain, mascot neeche se spring ki tarah kood ke aata hai.
2. **Facts:** har line pe ek kaagaz ka note tape ke saath "thap" se chipakta hai (bada se normal, halka ghumta hua). Mascot side mein khada hoke samjhata hai.
3. **CTA:** gol logo ghoom ke aata hai, "🔔 Follow करें" button, aur dono mascot khush.

**Transition:** har scene ke beech kaagaz phatne wala wipe. Sound mein whoosh aur pop.

**Captions:** neeche bolti hui line, jo shabd bol diye gaye wo peele ho jaate hain (karaoke).

**Audio:** Gemini TTS (Google AI Studio) se Hindi voice, har line alag (isse timing ekdum sahi rehti hai). Backup ElevenLabs. Background music code se banta hai (copyright-free), aur voice aane pe khud dheema ho jata hai.

Badlav karne ho to `templates/video.html` mein `render(t)` function hai. Ye har frame ko time `t` se banata hai.
