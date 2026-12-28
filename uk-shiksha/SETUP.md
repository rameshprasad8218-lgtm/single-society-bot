# Uttarakhand Shiksha Update Bot: Setup (ek baar, ~20 minute)

> Ye bot `single-society-bot` repo ke `uk-shiksha/` folder mein hai. Iski saari settings ke naam `UKS_` se shuru hote hain, taaki Single Society ke saath mix na ho.

Ye bot GitHub ke free computers pe chalta hai. Laptop band ho tab bhi kaam karta rahega.

| Kya | Kab |
|---|---|
| Notice check + poster | har 30 minute |
| Badi khabar pe papercut video | Telegram pe aapke "✅ Post karo" button dabane ke baad |
| Tips poster | roz subah 8:31 |

Pehli baar har website ke purane notice sirf yaad rakhe jaate hain, post nahi hote. Sirf naye notice post honge.

Keys aur tokens sirf aap khud **Settings → Secrets and variables → Actions** mein daalenge. Kisi ko chat mein mat bhejna.

## 1. Gemini key (notice padhna + voice), free
1. https://aistudio.google.com/apikey kholo, "Create API key" dabao.
2. GitHub repo (single-society-bot) → Settings → Secrets and variables → Actions → **New repository secret**
   - (Ye key repo mein pehle se hai, kuch nahi karna)

## 2. Telegram (channel + aapki approval)
1. Telegram mein @BotFather → `/newbot` → naam `Uttarakhand Shiksha Update Bot` → token milega.
   Secret: `UKS_TELEGRAM_BOT_TOKEN`
2. Naya **Channel** banao: `Uttarakhand Shiksha Update`, public link `ukshikshaupdate`. Bot ko channel ka **Admin** banao.
   Variable (Variables tab): `UKS_TELEGRAM_CHANNEL` = `@ukshikshaupdate`
3. Apne bot ko Telegram mein `/start` bhejo. Phir @userinfobot ko kuch bhejo, wo aapka id batayega.
   Variable: `UKS_TELEGRAM_OWNER_CHAT` = wo number

## 3. YouTube (video upload)
1. https://console.cloud.google.com → naya project → "YouTube Data API v3" Enable.
2. OAuth consent screen → External → apna email test user mein daalo.
3. Credentials → Create OAuth client ID → "Web application" → Authorized redirect URI: `https://developers.google.com/oauthplayground`
4. https://developers.google.com/oauthplayground → ⚙️ "Use your own OAuth credentials" → client id/secret daalo →
   scope `https://www.googleapis.com/auth/youtube.upload` → Authorize (channel wali ID se) → "Exchange authorization code for tokens".
5. Secrets: `UKS_YT_CLIENT_ID`, `UKS_YT_CLIENT_SECRET`, `UKS_YT_REFRESH_TOKEN`

## 4. Instagram + Facebook Page (optional, baad mein bhi)
Instagram account Professional (Creator/Business) hona chahiye aur ek Facebook Page se juda ho.
- Variables: `UKS_IG_USER_ID`, `UKS_FB_PAGE_ID`
- Secrets: `UKS_META_TOKEN`, `UKS_FB_PAGE_TOKEN` (Meta Graph API long-lived page token)

## 5. Test
Actions tab → **UK Shiksha: watch notices** → Run workflow → `dry_run` = `1`. Sab kuch sirf aapke Telegram pe aayega.
Theek lage to `UKS_DRY_RUN` variable `0` rakho (ya hata do). Bot apne aap chalta rahega.

## Settings (Variables, optional)
| Variable | Matlab | Default |
|---|---|---|
| `UKS_AUTO_VIDEO` | `1` = video bina approval ke post | `0` |
| `UKS_GEMINI_VOICE` | Gemini voice ka naam (Kore, Puck, Charon, Aoede...) | `Kore` |
| `UKS_VOICE_ENGINE` | `elevenlabs` = ElevenLabs voice use karo (secret `UKS_ELEVENLABS_API_KEY` + variable `UKS_ELEVENLABS_VOICE_ID`) | `gemini` |
| `MAX_POSTS_PER_RUN` | ek baar mein zyada se zyada posters | `4` |

Nayi website jodni ho to `sources.yaml` mein ek entry jod do.
