---
pr: 4465
branch: cursor/fix-4357-api-tracing-crash-c8ad
title: "fix(api): default-off database OTel instrumentation (#4357)"
author: cursoragent
reviewed_at: 2026-12-18
reviewer: the authoring agent (no separate reviewer; replaces github-actions heuristic #648)
head_sha: aef79be2b
verdict: approve-with-nits
---

# PR Review: fix(api): default-off database OTel instrumentation (#4357)

## Summary

`setup_telemetry` keeps FastAPI request spans and turns per-query database driver
instrumentation **off by default**, with `OTEL_INSTRUMENT_DATABASES=1` to opt in.
That matches the allowed overnight slice for #4357 (same crash class as #4176) without
claiming a root cause or live exit codes. The PR correctly uses `Refs #4357` so the
issue stays open for the owner's log check. Nothing blocking was found. The author
wrote this review, so it isn't an independent read.

## Scope of Change

- Files changed: 9 (including this review)
- Areas touched: api / tests / web_docs / ci (cherry-pick)
- Commits:
  - `d631ce78d` fix(api): default-off database OTel instrumentation (#4357)
  - `aef79be2b` chore(ci): accept Cursor cloud agent branch names in PR conventions
- Range reviewed: `origin/main..aef79be2b`

## CI Status

Subscribed to the head branch. Required checks (Frontend Build, Documentation Build,
Backend Tests, API Types) and PR conventions must be green before merge. **Do not
merge without human APPROVE.**

## Scans (secrets, fabricated data, personal data, destructive data changes)

- **Secrets:** none in the diff.
- **Fabricated data in a served path:** none (telemetry env gate only).
- **Personal data / privacy:** none. Existing `redact_request_span` path unchanged.
- **Nonprofit and neutral:** n/a.
- **Destructive or bulky data changes:** none.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None that block merge.

### 🔵 Nits

1. **Observability trade-off is intentional.** Default-off means production loses
   per-query DB spans until someone sets `OTEL_INSTRUMENT_DATABASES=1`. That is the
   hardening the issue allows when live cause is unknown; document the env var on the
   HF Space / deploy notes when the owner is ready to re-enable after log verification.
2. **Issue stays open.** Live exit 139/135 check and root-cause / version proof are
   still Done-when items on #4357. This PR must not be retitled to `Closes`.
3. **Cherry-pick `822c2f343`** duplicates #4453 while that PR is open. Harmless once
   either lands; if #4453 merges first, rebase may drop the conventions commit cleanly.

## Local verification

- `.venv/bin/python -m pytest tests/test_telemetry_db.py -k 'not apis_own_engine and not async_engine' -q` → 8 passed
  (includes new default-off / opt-in `setup_telemetry` tests)
- `ruff check api/telemetry.py tests/test_telemetry_db.py conftest.py` → clean
- Full `api.main` e2e cases deferred to CI Backend Tests (need full requirements install)

## Issue Done when (partial)

| Check | Met? |
|---|---|
| Live API logs / restarts checked for exit 139 / 135 | No — owner; left open via `Refs` |
| Cause found or version change keeps tracing on | No — not claimed |
| If live API can hit it: version change or DB tracing off until then | Yes — DB tracing off by default |

## Verdict

`approve-with-nits` — merge only after required CI is green **and** a human APPROVE.
Leave #4357 open.
