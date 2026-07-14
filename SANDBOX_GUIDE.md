# Parlure Pilot — Sandbox Guide

A gentle, plain-language walkthrough for getting the sandbox running and
understanding what you're looking at. It assumes **no prior experience**. Read
it top to bottom the first time; you can skim it later.

---

## First, the big picture (in plain words)

You have three stages planned. Here's where this build fits:

1. **Sandbox** ← *you are here.* You and a teacher, plus a couple of pretend
   "student" accounts, use the app privately to check that everything works and
   feels right. No real students, no real personal information, no money
   involved. If something breaks, nobody is hurt — you just fix it and try
   again.
2. **Live cohort** (later). The *same* app, but now real students use it. This
   is when hosting location and privacy rules start to matter.
3. **Full Parlure** (later still). You switch payments and subscription tiers
   back on and open it to the public.

This build is stage 1. To make it a clean sandbox, two things were changed from
the full product: **there are no usage limits** (a student can record unlimited
voice practice), and **everyone is treated as a top-tier "gold" member**, so
nobody hits a "please upgrade / pay" wall while testing.

---

## Some words you'll see, explained once

- **Terminal** (or "command line"): a text window where you type commands
  instead of clicking buttons. On macOS it's the **Terminal** app; on Windows
  it's **PowerShell**. Don't worry — you'll copy-paste the commands below.
- **Python**: the programming language Parlure is written in. You need it
  installed to run the app.
- **Server**: when you "run" Parlure, your own computer temporarily acts as the
  "server" — the machine that hosts the app. You then visit it in your browser,
  just like a website, except it's running locally on your machine.
- **localhost**: a nickname for "this very computer." The address
  `http://localhost:8000` means "the app running right here on my machine."
- **Database**: where the app remembers things (accounts, courses, progress).
  In the sandbox it's a single file called `parlure.db` inside the `data`
  folder — nothing to install or configure.
- **API key**: a secret password that lets the app talk to an outside AI
  service (Claude). You **don't need one** for the sandbox — the app has a
  built-in "pretend AI" mode. More on this below.
- **`.env` file**: a small text file holding the app's settings and secrets. We
  give you a template called `.env.example` to copy.

---

## Step 0 — Do you have Python?

Open your terminal and type this, then press Enter:

```bash
python3 --version
```

- If it prints something like `Python 3.11.5` (anything 3.10 or higher), you're
  ready — skip to Step 1.
- If it says "command not found" or a version below 3.10, install Python from
  <https://www.python.org/downloads/>. On Windows, during installation, **tick
  the box that says "Add Python to PATH"** — this matters.

---

## Step 1 — Open the project in your terminal

When you unzip the project you'll get a folder called `parlure-pilot-sandbox`.
In your terminal, move into it with the `cd` ("change directory") command. For
example, if it's in your Downloads:

```bash
cd ~/Downloads/parlure-pilot-sandbox
```

(On Windows PowerShell it's the same idea: `cd C:\Users\you\Downloads\parlure-pilot-sandbox`.)

You can confirm you're in the right place by listing the files:

```bash
ls        # macOS/Linux
dir       # Windows
```

You should see names like `app`, `README.md`, `requirements.txt`.

---

## Step 2 — Make a private workspace for the app's building blocks

Python projects use small add-on packages (libraries). To keep this project's
packages from tangling with anything else on your computer, we create an
isolated **virtual environment** — think of it as a clean, labelled box just for
Parlure.

Create the box (only needed once):

```bash
python3 -m venv venv
```

Now **activate** it (do this every time you open a fresh terminal for this
project):

```bash
# macOS / Linux:
source venv/bin/activate

# Windows (PowerShell):
venv\Scripts\Activate.ps1
```

When it's active you'll see `(venv)` at the start of your prompt line. That's
how you know the box is open.

> If Windows blocks the activate script with a security message, run this once,
> then try activating again:
> `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`

---

## Step 3 — Install the app's building blocks

```bash
pip install -r requirements.txt
```

This reads the `requirements.txt` list and downloads exactly the packages
Parlure needs. It takes a minute the first time. (If you're ever told
`pip` isn't found, your virtual environment probably isn't active — redo
Step 2.)

---

## Step 4 — Create your settings file

The app reads its settings from a file named `.env`. Copy the provided
template:

```bash
# macOS / Linux:
cp .env.example .env

# Windows (PowerShell):
copy .env.example .env
```

For the very first run you **don't need to edit anything** — the defaults are
made for exactly this. In particular:

- `PILOT_MODE=sandbox` is already set (unlimited usage, everyone "gold").
- The AI is in **mock mode** because `ANTHROPIC_API_KEY` is empty — meaning the
  app uses realistic *pretend* AI and needs no key or account. Perfect for a
  first look. (Turning on the *real* AI is Step 8, optional.)

There's one thing worth doing before real use: set a secret key. Generate one:

```bash
python3 -c "import secrets; print(secrets.token_hex(32))"
```

Copy what it prints, open `.env` in any text editor, and replace the
`SECRET_KEY=` value with it. (This is the secret used to keep logins secure. Any
long random string is fine.)

---

## Step 5 — Put some demo content in

This command creates a demo teacher, a demo student, and a ready-made Québécois
French course so there's something to look at:

```bash
python -m app.seed
```

It prints a confirmation and the two logins. Both use the password `demo1234`.
Running it again later is harmless — it notices the demo is already there and
does nothing.

---

## Step 6 — Start the app

```bash
uvicorn app.main:app --reload
```

`uvicorn` is the little engine that runs the app. `--reload` means it
automatically restarts whenever you change a file — handy while exploring. You'll
see a line ending in `http://127.0.0.1:8000` (that's the same as
`http://localhost:8000`).

Leave this terminal window running. To **stop** the app later, click that window
and press `Ctrl+C`.

---

## Step 7 — Open it and take the tour

Open **http://localhost:8000** in your browser and sign in:

| Who | Email | Password |
|---|---|---|
| Teacher (Sophie) | `prof@parlure.app` | `demo1234` |
| Student (Amina)  | `eleve@parlure.app` | `demo1234` |

A good 10-minute first tour:

1. **As the student**, the home page offers a *"I have 10 minutes"* picker that
   suggests a lesson fitting your spare time. Open *Québécois 101*. Notice
   module 1 is open and modules 2–3 are **locked**, each showing why.
2. Do module 1 and **fail the quiz on purpose** — the next module stays locked.
   Now pass it (60% or more) and watch module 2 unlock. This is the core
   "earn your way forward" mechanic.
3. Use *Poser une question* (ask a question). Type something close to an
   existing question — the app instantly surfaces the matching answer from its
   bank instead of bothering the teacher. That's the deduplication feature.
4. Open a *Fil vocal* (voice thread) and record a short voice note in the
   browser. In the sandbox you can record as many as you like — no limits.
5. **Now log out and sign in as the teacher.** You'll see the class roster with
   each student's progress, the queue of questions to answer, and any
   live-class requests.
6. Try *Créer un cours (IA)* — the AI course builder. Upload any PDF or text
   file, and watch the two-step safety process: first you approve the proposed
   outline, then (after content is generated) you review and publish. Nothing
   the AI writes reaches students until you, the teacher, approve it **twice**.

That's the whole product in a nutshell.

---

## Step 8 (optional) — Turn on the *real* AI

Mock mode is great for a first look, but the real value of the pilot is testing
**genuine** AI-generated course quality with your teacher. Here's how to switch
it on, step by step.

### Getting an Anthropic (Claude) API key

1. Go to <https://console.anthropic.com> and sign in, or create an account.
2. Open **Billing** and add a payment method. API usage is pay-as-you-go and is
   **separate** from any Claude.ai chat subscription you might have. Generating a
   course costs a few cents; a key won't work until billing is set up.
3. In the left menu, open **API Keys**.
4. Click **Create Key**, name it something like `parlure-pilot`, and **copy the
   key right away** — you won't be able to see it again after closing the box. It
   begins with `sk-ant-`.
5. Open your `.env` file and paste it in:
   ```
   ANTHROPIC_API_KEY=sk-ant-...your-key-here...
   ```
6. Save the file. Stop the app (`Ctrl+C`) and start it again (Step 6).

That's it — the course builder now uses the real Claude model. You can confirm
the mode any time by visiting **http://localhost:8000/api/health**, which shows
`"ai_mode": "live"` once a key is set (and `"pilot_mode": "sandbox"`).

> **Keep the key private.** Never share it or post it publicly, and never commit
> your `.env` file to the internet (the project is already set up to ignore it).
> If a key ever leaks, delete it in the Anthropic console and make a new one.

Voice transcription (turning student recordings into text) stays off for now —
that's wired up for the live-cohort stage, not the sandbox.

---

## Checking everything works

The project comes with an automatic test suite — a set of self-checks. Run it
any time:

```bash
pytest -q
```

You should see `8 passed`. These run against a temporary throwaway database, so
they never touch your real demo data. They confirm login, the teacher approval
gates, the lock/unlock logic, the Québécois `-tu` question handling, and that
the sandbox correctly allows unlimited voice threads.

---

## When you're ready for real students

That's the **live cohort** stage, and it needs the app running online (not just
on your laptop) plus a few privacy steps required by Québec law. All of that is
covered in **DEPLOY_GUIDE.md**. Don't rush there — get comfortable in the
sandbox first.

---

## If something goes wrong

- **`command not found: uvicorn` (or `pip`)** — your virtual environment isn't
  active. Redo Step 2; you should see `(venv)` in your prompt.
- **"Address already in use" / port 8000 busy** — something else is using that
  door. Start on a different one: `uvicorn app.main:app --reload --port 8001`,
  then visit `http://localhost:8001`.
- **The page won't load** — make sure the terminal from Step 6 is still running
  and hasn't shown an error. That window *is* the app; closing it stops it.
- **I want to start fresh** — stop the app, delete the file `data/parlure.db`,
  and run `python -m app.seed` again. You're back to a clean demo.
- **AI key errors** — either leave `ANTHROPIC_API_KEY` empty to use mock mode,
  or double-check the key is pasted correctly and billing is enabled in the
  Anthropic console.
