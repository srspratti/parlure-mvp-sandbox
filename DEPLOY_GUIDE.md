# Parlure Pilot — Deployment Guide

How to put Parlure **online** so other people can use it, explained for someone
who hasn't deployed an app before. Concepts are spelled out as we go.

> **You do not need this for the sandbox.** Testing on your own laptop (see
> SANDBOX_GUIDE.md) is enough to validate the product with your teacher. Come
> here when you're ready to let **real students** in — the **live cohort**
> stage.

---

## What "deploying" even means

Right now, when you run Parlure on your laptop, *your laptop is the server* —
the computer hosting the app. It only works while your laptop is on, awake, and
running the app, and only you can reach it.

**Deploying** means putting the app on a computer that stays on 24/7 in a data
centre, with a real web address (like `https://parlure-pilot.example.com`) that
anyone you invite can open from their own devices. You rent that always-on
computer from a **hosting provider**.

You don't manage a physical machine. Modern hosting providers let you point them
at your code and they run it for you. That's the approach below.

---

## The one rule you must not skip: keep data in Québec/Canada

Québec's **Law 25** governs the personal information of Québec residents. The
moment real students use Parlure, you're storing their personal data — names,
emails, learning progress, and voice recordings (a recording of someone's voice
is personal data). The law expects you to handle that data responsibly, and the
safe, standard choice is to **host it in a Canadian region**, ideally Montréal.

Every serious hosting provider lets you choose a **region** (the physical
location of the servers). You will pick a **Montréal** or **Canada** region for
both the app and its database. Names you'll see:

- **Montréal**: `yul` (Fly.io), `northamerica-northeast1` (Google Cloud)
- **Canada Central**: `ca-central-1` (AWS)

Whenever a setup screen asks for a region, choose one of those.

---

## Two things every deployed app needs

### 1. A real database (not the laptop file)

In the sandbox, Parlure stores everything in a single file (`data/parlure.db`)
using **SQLite** — simple and perfect for one machine. For real users online you
want **PostgreSQL** ("Postgres"), a proper database service that handles many
users at once and is backed up. Good news: Parlure already supports Postgres —
you just give it a connection address and it uses it. No code changes.

A Postgres "connection string" (the address + password) looks like this:

```
postgresql+psycopg://username:password@host-address:5432/databasename
```

Your hosting provider gives you this when you create a Postgres database. (If the
one they give you starts with `postgresql://`, change the beginning to
`postgresql+psycopg://` — that just tells Parlure which driver to use.)

### 2. Secret settings, kept out of the code

Things like your secret key and API keys must **not** live in the code where
they could leak. Instead, hosting providers give you a place to enter
**environment variables** — named secret settings the platform injects into the
app when it runs. You'll set these (details below) instead of using a `.env`
file.

---

## What you'll set as environment variables

When you deploy, set these in the hosting provider's dashboard:

| Name | Value | Why |
|---|---|---|
| `PILOT_MODE` | `sandbox` | Keeps quotas lifted / everyone "gold" for the pilot. (Set to `off` only for the full paid launch.) |
| `ENVIRONMENT` | `prod` | Turns on secure-only login cookies. |
| `SECRET_KEY` | a long random string | Keeps logins secure. Generate one (below). |
| `DATABASE_URL` | your Postgres connection string | Where real data lives (Montréal region). |
| `ANTHROPIC_API_KEY` | your `sk-ant-...` key | Turns on the real AI course builder. |
| `ANTHROPIC_MODEL` | `claude-sonnet-4-6` | Which AI model to use. |

Generate the secret key on your own machine with:

```bash
python3 -c "import secrets; print(secrets.token_hex(32))"
```

---

## Deploying — the recommended path (Fly.io, Montréal)

Parlure already includes a **Dockerfile** — a recipe that tells any host exactly
how to build and run the app. This makes deployment much simpler, because the
host doesn't need to guess anything. We'll use **Fly.io** because it has a
Montréal region (`yul`) and reads that Dockerfile directly. (Other hosts work
too — see the note at the end.)

### Step 1 — Put your code somewhere the host can read it

Most hosts deploy from a **Git repository** (a versioned copy of your code,
usually on GitHub). If you've never used Git: it's a tool that tracks your code's
history and lets services fetch it. Install it from <https://git-scm.com>, then
in your project folder run:

```bash
git init
git add .
git commit -m "Parlure pilot sandbox"
```

Then create an empty repository on <https://github.com> and follow its
on-screen "push an existing repository" instructions. Your project's
`.gitignore` already prevents secrets (`.env`), the local database, and the
`venv` box from being uploaded — which is exactly what you want.

### Step 2 — Install the Fly.io tool and sign in

Follow <https://fly.io/docs/hands-on/install-flyctl/> to install their command
(`flyctl` / `fly`), then:

```bash
fly auth signup     # or: fly auth login
```

### Step 3 — Create the app in the Montréal region

From your project folder:

```bash
fly launch
```

It notices the Dockerfile and asks a few questions. Choose:

- **Region**: `yul` (Montréal) — this is the Law 25 step, don't skip it.
- When asked about a **Postgres database**, say **yes** and let it create one
  **in the same `yul` region**. Fly will automatically set your `DATABASE_URL`
  for you.
- If it offers to deploy immediately, you can say no for now and set your
  secrets first (next step).

### Step 4 — Set your secret settings

```bash
fly secrets set ENVIRONMENT=prod
fly secrets set SECRET_KEY=paste-your-generated-key-here
fly secrets set PILOT_MODE=sandbox
fly secrets set ANTHROPIC_API_KEY=sk-ant-your-key      # optional but recommended for the live pilot
fly secrets set ANTHROPIC_MODEL=claude-sonnet-4-6
```

(You don't set `DATABASE_URL` by hand if Fly created the database for you — it's
already set.)

### Step 5 — Deploy

```bash
fly deploy
```

Fly builds the app from the Dockerfile and starts it. The app's Dockerfile is
set up to **automatically create the demo accounts and course on first boot**,
so once it's live you can log straight in with `prof@parlure.app` /
`eleve@parlure.app` (`demo1234`).

### Step 6 — Open it and secure it

```bash
fly open
```

This opens your live app in the browser. Fly gives you an `https://` address
automatically (the "s" means encrypted — required for real users).

**Immediately** log in as the teacher and change the demo password, and either
delete the demo student account or leave it for testing. Never leave default
passwords on a site real people can reach.

---

## Before real students log in — the Law 25 checklist

The sandbox intentionally leaves these out because it has no real users. For the
**live cohort**, treat this as required groundwork (practical guidance, not legal
advice — for a real cohort, have someone familiar with Law 25 review it):

- [ ] **Data hosted in a Montréal / Canada region** — the app *and* the database
      *and* any voice-recording storage. (Fly `yul` covers the app + database;
      when you wire up cloud storage for audio later, choose `ca-central-1`.)
- [ ] **HTTPS everywhere** — the padlock in the browser. Fly provides this
      automatically; confirm your address starts with `https://`.
- [ ] **Consent at sign-up** — a clear, plain-language notice of what you collect
      (name, email, progress, voice recordings) and why, which the student
      agrees to. This is new work to add to the registration screen. (Parlure's
      data model already has a place to record consents.)
- [ ] **A way to delete a person's data** on request — their account, progress,
      questions, and recordings.
- [ ] **A named person responsible for privacy** — Law 25 requires you to
      designate one.
- [ ] **A short, readable privacy policy** you can share with students and the
      teacher.
- [ ] **Backups** of the database on a schedule (managed Postgres usually offers
      this with a checkbox).
- [ ] **Basic error alerting** so you learn about problems students won't report.

---

## Turning on real voice (for the live cohort)

In the sandbox and early live pilot, students record voice notes and the teacher
simply listens. If you later want automatic transcription (speech → text), that
lives in one clearly marked function, `transcribe()` in `app/services/ai.py`,
ready to connect to a speech service (such as Whisper). Until you build that out,
everything else works — the teacher just plays the audio. Keeping this optional
means you don't block the pilot on it.

---

## A note on other hosting providers

The same three ingredients apply anywhere: **a Canadian region**, **a managed
Postgres database**, and **your secrets as environment variables**. Because
Parlure ships with a Dockerfile, most modern hosts can run it:

- **Google Cloud Run** — region `northamerica-northeast1` (Montréal), with a
  Cloud SQL Postgres in the same region.
- **AWS (ECS/Fargate or App Runner)** — region `ca-central-1`, with an RDS
  Postgres in the same region.
- **Render / Railway** and similar — choose a Canadian region if offered; set the
  same environment variables; point them at your repo.

Whichever you pick, set the environment variables from the table above, choose a
Canadian region, and confirm the final address is `https://`.

---

## Moving from the laptop database to Postgres — what to know

The only technical nuance: on your laptop, Parlure creates its database tables
automatically each time it starts. That's fine for the sandbox. For a real
Postgres database that will accumulate real student data, you should eventually
manage changes to the database structure with a **migrations** tool (Alembic) so
you can evolve it without losing data. You don't need this to launch the pilot —
the app creating its tables on first boot is enough to get going — but plan to
adopt it before you start changing the data model against a live database.
