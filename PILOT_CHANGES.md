# What makes this the "Sandbox Pilot" (changes from the full MVP)

This build **is** the full Parlure MVP. Only a handful of small, reversible
changes turn it into the sandbox pilot. They're listed here so you know exactly
what to flip back for the full launch, and so nothing about the pilot is hidden.

Everything is gated behind one setting: `PILOT_MODE` (in `.env`, default
`sandbox`). Set `PILOT_MODE=off` to restore full-product behaviour.

---

## The changes

1. **Voice-thread quotas lifted** (`app/config.py`, `app/routers/api.py`)
   In `sandbox`, the per-tier monthly voice quota is treated as unlimited, and
   the quota check in the thread-creation endpoint is skipped entirely. Testers
   never hit the `402` paywall. With `PILOT_MODE=off`, the original per-tier
   limits (`VOICE_QUOTA_BASIC/PREMIUM/GOLD`) and the `402` response return
   unchanged.

2. **Everyone is "gold"** (`app/seed.py`, `app/routers/api.py`)
   The two seeded demo accounts are created as `gold`, and new self-registered
   accounts are assigned `gold` in `sandbox`. This removes tier asymmetry so no
   tester sees upgrade prompts. With `PILOT_MODE=off`, new learners start on the
   original trial tier (`premium`) and teachers on `basic`.

3. **Health endpoint reports pilot mode** (`app/routers/api.py`)
   `/api/health` now also returns `"pilot_mode"`, so you can confirm at a glance
   which mode a running instance is in. (Purely additive.)

That's the entire pilot surface. Payments, tiers, and quotas are otherwise
untouched in the code — they're simply bypassed while `PILOT_MODE=sandbox`.

---

## A bug fix included in this build (applies to all modes)

**Québécois `-tu` interrogative particle in Q&A dedup**
(`app/services/similarity.py`)

The Q&A duplicate-detection normalizer stripped accents and split on hyphens,
which turned the postverbal interrogative `-tu` (as in « Tu viens-**tu** ? » =
« Est-ce que tu viens ? ») into a bare `tu`, which was then discarded as a
stopword. Effect: a yes/no question collapsed onto the plain statement it was
built from, causing false "duplicate" matches.

Fix: before tokenizing, a hyphenated `-tu` is rewritten to a distinct marker
token (`qtu_particle`) that survives stopword filtering, so the interrogative
form stays distinguishable from the statement. Covered by the regression test
`test_tu_particle_not_conflated_with_statement` in `tests/test_smoke.py`.

This fix is not pilot-specific — it's a correctness improvement that should
carry forward to the full product.

---

## How to return to full-product behaviour

1. In `.env`, set `PILOT_MODE=off`.
2. Set the real quotas you want via `VOICE_QUOTA_BASIC/PREMIUM/GOLD`.
3. (For the full launch) wire up real payments to set `users.tier` — the gating
   logic already reads the tier field, as documented in the README's stub list.

No code needs to be deleted; the pilot behaviour is entirely switch-driven.
