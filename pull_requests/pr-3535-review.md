---
pr: 3535
issue: 3532
verdict: approve-with-nits
reviewer: Claude Opus 5.5 (agent self-review against .claude/review-rubric.md)
date: 2026-12-14
---

# PR #3535 review: keep cached topic answers until the served data changes, and warm every worker

## Scans
- Secrets: none (pre-commit secret hooks passed; `.env` is gitignored and not in the diff).
- Fabricated data in a served path: none; the cache returns the routes' own answers.
- Personal data: no change to what is cached (public GET routes, no `Authorization`, no `Set-Cookie`); nothing new is logged.
- Destructive data changes: none. The version query only reads catalogue statistics.

## Correctness
- Found and fixed in review: a plain sum of write counts would miss a dbt rebuild that writes as many rows as the table it
  replaces (a 51-row per-state mart). The version now hashes each table's id with its count; a rebuilt table has a new id.
- A failed version check returns None: the plain 5-minute life applies, the request is served, and stored answers keep
  their expiry (no stampede on a struggling database).
- Concurrency: the check time is set before the await, so concurrent requests ask once per minute per worker.
- Staleness bound: Postgres flushes table statistics within about a second of a commit (up to a minute when busy), and the
  check runs once a minute, so a rebuild shows within about two minutes. Inner `cached_call` caches (60 s) add at most a
  minute.
- The browser/CDN header keeps `s-maxage=300`: a CDN can't see the version, so it must not hold an answer for hours.

## Tests and docs
- core-lib 104 passed (5 new), hosting warm tests 5 passed (1 new), API tests 37 passed / 4 skipped (data version: 3).
- Measured on a 4-worker branch API: after 8 warm passes, 30 of 32 repeat calls hit (~0.005 s against 1.5–4.6 s).
- Docs: `rate-limits.md` (response cache, settings table), `api-warm-up.md`.

## Nits
- Any write to a served schema (including unrelated tables) drops the whole cache; that only costs a re-read.
- Not checked on production (Lakebase). `pg_stat_user_tables` is standard Postgres; a failure falls back to today's behaviour.
