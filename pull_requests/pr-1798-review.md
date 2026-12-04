---
pr: 1798
branch: fix/1775-stance-choice-app-owned
title: "fix(hosting): the story's answers table is on the list of tables the live app owns"
author: jcbowyer
reviewed_at: 2026-12-04
reviewer: read-only subagent (Sonnet) and coordinator (Claude Opus 5.5)
verdict: approve-with-nits
---

# PR Review: fix(hosting): the story's answers table is on the list of tables the live app owns

## Summary

Refs #1775. `stance_choice_response` (readers' Yes, No and Pause answers) was on neither `RUNTIME_OWNED` nor `PII_EXCLUDE_TABLES`. It is now on both, and a test fails if the answers route creates a table that is not on the list.

The reviewer checked what changes:

- Nothing new is copied or skipped by a publish, because copies follow the allow-list.
- The table leaves the "unclassified" warning.
- `--only` now refuses it.
- `make backup-public` now leaves it out.

The strongest finding was a docs contradiction about personal data. It is fixed on the branch.

## CI Status

The four required checks re-run on the head commit. Local: `pytest packages/hosting/tests` 51 passed, with no test database.

## Scans

- Secrets, fabricated data and destructive changes: clean.
- Personal data: no new personal data is added. Finding 1 below corrects a false claim about an existing dump.

## Findings

### 🔴 Blocking

None.

### 🟡 Should fix: fixed on the branch

1. **`quickstart.md` called `make backup-neon` "PII-free" and "civic-only by construction".** It runs a plain `pg_dump` of the live database, where the running app writes `user` and `contact_submission`. The quickstart now says only `backup-public` is PII-free, and that a `backup-neon` dump holds the live app's user tables. Changing the target itself stays in #1775.

### 🔵 Nits

1. The test's regex finds `CREATE TABLE IF NOT EXISTS public.x` in `stance.py` only. Left.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Refs #1775 |
| Tests | Yes | Written first and watched failing; the package's tests pass |
| Docs | Yes | `where-you-stand-game-design.md`, `quickstart.md` (corrected in review) |
| Privacy | Yes | Makes a copy safer and a claim true |

## Verdict

approve-with-nits.
