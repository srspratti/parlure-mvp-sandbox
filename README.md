# Parlure — Pilot (Sandbox)

> **This is the sandbox pilot build.** It's the full Parlure MVP with one
> deliberate change: subscription tiers and payments are out of scope for beta
> testing, so **voice-thread quotas are lifted** (unlimited) and every account
> behaves like "gold". Flip `PILOT_MODE=off` in `.env` to restore the real
> per-tier quota behaviour for the full launch. New to the project? Start with
> **SANDBOX_GUIDE.md**; deploying it online is covered in **DEPLOY_GUIDE.md**.

Teacher-led LMS for **Québécois French**: teachers upload a PDF, AI assembles a
structured multimodal course behind two mandatory teacher approval gates;
learners progress through prerequisite-locked modules, exchange **voice notes**
with their teacher, get instant answers from a **deduplicated Q&A bank**, and
fill spare minutes with **time-fit micro-lessons**.

One deployable FastAPI service = JSON API + server-rendered web UI.
The same API (Bearer-token ready) will serve the Flutter mobile apps.

---

## Quick start (2 minutes, no API key needed)

```bash
pip install -r requirements.txt
python -m app.seed          # demo users + a full Québécois A1 course
uvicorn app.main:app --reload
```

Open **http://localhost:8000** and sign in:

| Role | Email | Password |
|---|---|---|
| Teacher (Sophie) | `prof@parlure.app` | `demo1234` |
| Learner, Premium (Amina) | `eleve@parlure.app` | `demo1234` |

Or with Docker: `cp .env.example .env && docker compose up --build`

Run the test suite: `pytest -q` (7 end-to-end smoke tests, throwaway DB).

### A good 5-minute demo path
1. **Learner** → home shows *« J'ai 10 minutes »* time-fit picker (F6). Open
   *Québécois 101*: module 1 open, modules 2–3 locked with reasons (F2).
2. Do module 1, **fail the quiz on purpose** → still locked. Pass ≥ 60 % →
   module 2 unlocks on the progress rail.
3. *Poser une question* → type « c'est quoi le -tu dans les questions ? » →
   the seeded Q&A bank surfaces the answer instantly; click *« Ça répond à ma
   question »* (deflection logged) or escalate to the teacher (F5).
4. *Fil vocal* → record a voice note in the browser (F3).
5. **Teacher** → dashboard shows roster + per-student progress, the question
   queue, live-class requests (F8/F4).
6. *Créer un cours (IA)* → upload any PDF/.txt + instructions → **Gate 1:**
   edit/approve the outline (modality-coverage warnings shown, F1.4) → draft
   generated → **Gate 2:** review & *Publier* → learners notified (F1/F1.6).

## AI: mock vs. live

| | Mock (default) | Live |
|---|---|---|
| Trigger | `ANTHROPIC_API_KEY` empty | key set in `.env` |
| Course builder | Deterministic outline/lessons derived from your document — full pipeline demoable offline | Claude generates outline + full lesson content from the PDF |
| Q&A draft for teacher | — | Claude drafts an answer the teacher edits (F5.4) |
| Voice-note teacher notes | — | Pronunciation/grammar notes from the transcript (F3.4) |

`/api/health` reports the active mode. **Hard rule enforced in code:** AI output
is only ever shown to *teachers* for approval — nothing AI-generated reaches a
learner without a teacher gate, and voice-note AI notes are never sent to
learners.

## What's implemented vs. stubbed (honest list)

**Fully working:** auth (JWT, cookie + Bearer) · roles · course/module/lesson
model · prerequisite locking with quiz thresholds + *sticky unlock* (new
content never re-locks earned modules) · quizzes with server-side grading ·
xAPI-shaped progress events · time-fit selector · voice threads with browser
recording (**quotas lifted in sandbox**; per-tier `402` enforcement returns
when `PILOT_MODE=off`) · Q&A dedup (TF-IDF cosine, threshold configurable, with
the fr-CA `-tu` interrogative particle correctly preserved) with deflection
tracking · builder pipeline with both teacher gates + modality audit · in-app
notifications · live-class request→schedule flow · teacher roster/progress ·
pytest suite (8 tests).

**Stubbed / seams left for Phase-1 completion:**
- **Payments** — `users.tier` flag only; wire RevenueCat + Stripe webhooks.
- **Push/email** — in-app notifications only; add OneSignal/Postmark senders
  in `services/learning.notify`.
- **STT/TTS** — `services/ai.transcribe()` returns `None` (hook Whisper);
  audio lessons show transcripts, TTS render (Azure fr-CA voices) not called.
- **Media** — local-disk adapter; implement `S3Storage` (same 2-method
  interface) in `services/storage.py` for `ca-central-1`.
- **Live video** — schedule stores a placeholder Daily.co URL; create real
  rooms via their API at booking time.
- **Q&A embeddings** — TF-IDF is fine for hundreds of Q&As; the
  `similarity.rank()` contract is pgvector-ready.
- **H5P** — lesson `type` reserved; embed `h5p-standalone` in a WebView next.
- **Migrations** — `create_all` on boot; adopt Alembic before schema churn.
- **Flutter apps** — not included; the API is mobile-ready (Bearer auth,
  JSON everywhere, `/api/media` streaming).

## Deploying (Law 25: keep data in Canada)

- **Fly.io**: `fly launch` → region `yul` (Montréal); mount a volume at
  `/srv/parlure/data`, set `SECRET_KEY`, `ENVIRONMENT=prod`.
- **Cloud Run** (region `northamerica-northeast1`) or **ECS/Fargate**
  (`ca-central-1`) + managed Postgres in the same region; set `DATABASE_URL`.
- Behind TLS only — cookies are `Secure` when `ENVIRONMENT=prod`.

## Repo map

```
app/
  config.py            env-driven settings (quotas, AI, thresholds)
  models.py            full data model (xAPI-shaped progress)
  security.py          PBKDF2 + JWT (cookie & Bearer)
  seed.py              demo users + Québécois A1 course + Q&A bank
  routers/api.py       learner-facing JSON API
  routers/teacher_api.py  dashboard, builder gates, publish, scheduling
  routers/web.py       server-rendered pages
  services/ai.py       Claude wrapper + deterministic mock (same interface)
  services/builder.py  PDF → outline → gate → generate → gate → publish
  services/learning.py locking, sticky completion, time-fit, notifications
  services/similarity.py  Q&A dedup (TF-IDF; pgvector-ready contract)
templates/  static/    web UI («route nord» theme, module rail signature)
tests/test_smoke.py    7 end-to-end tests incl. sticky-unlock regression
```

## Suggested next steps
1. RevenueCat/Stripe → real tiers (the gating logic already reads `tier`).
2. Whisper transcription → unlocks live-mode teacher voice notes (F3.4).
3. Alembic + Postgres/pgvector in `ca-central-1`.
4. Flutter learner app against this API.
5. Recruit 2–4 founding teachers; the builder gets them publishing in an hour.
