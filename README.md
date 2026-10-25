# clearcut.data — automated reels that explain and test things with data

Short vertical videos that test popular claims with real data, made daily on free tiers.

```
topic (topics.yaml, weekly ideas, or /topic in Telegram)
  ──► recipe: fetch data, run the test, write the method + limits (code, not AI)
  ──► writer agent ⇄ reviewer agent (up to 3 rounds; numbers locked by code)
  ──► Kokoro voice ──► frames rendered ──► visual reviewer checks layout ──► final render + cover
  ──► Telegram: cover, video, exact caption + hashtags, fact sheet, agent notes
  ──► ✅ Approve / 🚀 Publish now / ✏️ Request changes (type why → revised and re-sent) / 🗑 Drop
  ──► Instagram Reels (with cover) + YouTube Shorts
```

Telegram taps reach a Cloudflare Worker (`worker/`), which stores them in R2 and wakes the
`Bot` workflow within seconds. Commands: `/topic <claim>`, `/queue`, `/wishlist`, `/make`, `/help`.

| Piece | Where | Free tier |
|---|---|---|
| Schedules + rendering | GitHub Actions | unlimited on a public repo, 2,000 min/month private |
| Instant Telegram replies | Cloudflare Worker (`worker/`) | 100k requests/day free |
| Video template | `video/` (Remotion, React) | free for individuals / teams ≤ 3 |
| Data + stats | `pipeline/reelbot/recipes/` | Open-Meteo, more sources per recipe |
| Narration polish, ideas | Claude via your Pro plan (Gemini/Groq optional fallbacks) | no extra cost |
| Voice | Kokoro (open-source, CPU) | free, commercial use OK |
| Storage | Cloudflare R2 | 10 GB stored, no egress fees; videos auto-delete after 30 days |
| Review | Telegram bot | free |
| Publishing | Instagram Graph API, YouTube Data API | free |

## Run it locally

```bash
cd video && npm install
```

```bash
cd pipeline && py -3 -m venv .venv && .venv/Scripts/pip install -r requirements.txt
```

```bash
cd pipeline && .venv/Scripts/python -m reelbot make --no-notify
```

The MP4 lands in `video/out/`. To tweak the design live: `cd video && npm run studio`.

Commands: `make [--topic ID] [--no-notify]`, `inbox`, `work`, `poll`, `ideas [-n 5]`, `check`.

## Go live (one-time setup, ~1 hour)

1. **GitHub**: push this folder to a repo (public = unlimited Action minutes; secrets stay secret).
   Add everything from `.env.example` as *Settings → Secrets and variables → Actions* secrets.
2. **Telegram**: create a bot with @BotFather → `TELEGRAM_BOT_TOKEN`. Send it any message.
   Your numeric id (from @userinfobot) → `TELEGRAM_CHAT_ID`.
3. **Cloudflare R2**: create a bucket (keep it private) and an R2 API token with read/write →
   `R2_ACCOUNT_ID`, `R2_ACCESS_KEY_ID`, `R2_SECRET_ACCESS_KEY`, `R2_BUCKET`.
   Instagram fetches the video through a short-lived signed link.
4. **Claude**: run `claude setup-token` (needs a Pro/Max plan) → `CLAUDE_CODE_OAUTH_TOKEN`.
   Each reel uses a few short Sonnet prompts from your plan's allowance. Optional fallbacks: `GEMINI_API_KEY`, `GROQ_API_KEY`.
5. **Instagram**: switch the account to Professional (Creator/Business). At developers.facebook.com create an app,
   add *Instagram → API setup with Instagram login*, add your account, generate a token with
   `instagram_business_basic` + `instagram_business_content_publish` → `IG_ACCESS_TOKEN`.
   The pipeline refreshes it weekly, so it never hits the 60-day expiry.
6. **YouTube**: in Google Cloud Console enable *YouTube Data API v3*, create an OAuth client
   (*Desktop app*), set the consent screen to **In production** (in *Testing*, refresh tokens die after 7 days).
   Run `python pipeline/yt_auth.py <client_id> <client_secret>` → `YT_*` secrets.
   ⚠️ Until Google audits your API project, API uploads are forced to **private**. Apply for the audit early
   ("YouTube API Services audit" form); meanwhile flip videos public by hand in YouTube Studio.
7. Run *Actions → Make reel → Run workflow* once and check Telegram.

Daily rhythm: 05:30 UTC a draft arrives on Telegram with the fact sheet → tap **Approve** (publishes at
`PUBLISH_HOUR_UTC`, max one per day), **Publish now**, **Redo** (re-queues the topic) or **Reject**.
Mondays you get 5 topic ideas; tap **Queue** on the good ones.

## Adding a new kind of claim (recipe)

A recipe is a function in `pipeline/reelbot/recipes/` registered with `@recipe(name, description)`.
It gets the topic's `params`, fetches data, runs the test and returns a `RecipeResult`: scenes (using the
scene types in `video/src/types.ts`), a fact sheet, sources and a verdict. The description is what the
idea generator reads, so list the params there. Use `stats.verdict_for_claim` so a small sample comes out
as INCONCLUSIVE rather than a confident MYTH.

Good next recipes on free data: Our World in Data / World Bank indicators ("X country is richer than Y"),
FRED ("stocks always fall in September"), Wikidata ("Nobel winners are older now"), football-data.org.

## Free-tier fine print

- **Open-Meteo's free API is for non-commercial use.** Fine while you build an audience; once the account
  earns money, switch the weather recipe to NOAA GHCN-Daily (public domain) or buy Open-Meteo's plan.
- Keep the "Narration is AI-generated" line in captions (it's added automatically).
