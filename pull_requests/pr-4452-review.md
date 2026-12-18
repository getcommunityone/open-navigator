---
pr: 4452
branch: cursor/fix-4305-strip-stamps-backfill-c8ad
title: "fix(ingestion): add bounded LocalView stamp backfill CLI (#4305)"
author: cursoragent
reviewed_at: 2026-12-18
reviewer: cloud agent (same session that wrote the change)
verdict: approve-with-nits
---

# PR Review: bounded LocalView stamp backfill CLI

## Summary

Adds a packages/ operator CLI that counts remaining LocalView caption stamps in the gold marts, runs one
timed `strip_timestamps_batch` dbt rebuild, prints big-jobs arithmetic, and can redo speaker intros for the
same videos. It does not start a multi-day warehouse job. The strip rule itself already shipped in #4311; this
advances the reopened #4305 backfill path safely. Verdict: approve-with-nits.

## Scope of Change

- Files changed: 3 (+484 / -6)
- Areas touched: packages / web_docs
- Commits:
  - `4421745eb` fix(ingestion): add bounded LocalView stamp backfill CLI (#4305)
- Range reviewed: `origin/main..HEAD`

## CI Status

| Check | Status |
|---|---|
| (pending at review write) | not yet reported on this head |

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: clean (only a refuse-production `neon.tech` URL check; no credentials).
- Fabricated data in a served path: clean (no api/web_app changes; 72,387 is the dated warehouse count from the issue).
- Personal data: clean.
- Destructive / bulky data changes: clean (bronze untouched; no `data/cache` deletes; default is count-only).

## Strengths

- Transformations stay in dbt; Python only measures, invokes the existing batch var, and coordinates intros.
- One batch per `--apply` invocation matches the big-jobs rule; >3-day projection warns / refuses without `--force`.
- Speaker-intro redo is optional on the same sitting, closing a nit from #4311's review.
- Unit tests cover projection arithmetic without a warehouse.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

None verified.

### 🔵 Nits / suggestions (Minor)

- Branch name uses the cloud-agent `cursor/` prefix rather than AGENTS.md's `<type>/<issue>-<slug>`; acceptable for this
  run's branch policy, but PR conventions may warn.
- Live remaining count and a timed batch were not run here (no warehouse). The first real `--apply --batch 50` on the
  local warehouse is the proof; paste the arithmetic into #4305 when available.
- `official_mentions` character positions are still called out in the docs as needing a same-sitting redo; the CLI
  only wires `speaker_intros`. A follow-up only if positions drift in practice after a batch.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | yes | Refs #4305 (backfill not finished; issue stays open) |
| Conventional Commits | yes | |
| No fabricated data | yes | |
| New Python in packages/ | yes | `python -m ingestion.youtube.strip_caption_stamps` |
| dbt for transformations | yes | strip remains in the macro / staging models |
| Docs | yes | updates governed page |
| Tests | yes | projection + command shape |
| Shared libraries | yes | ingestion tests run; core_lib stamp tests still pass |

## Test Coverage

- Ran: `pytest` for `test_strip_caption_stamps.py` and `test_inline_timestamps.py` (15 passed); `ruff check` clean.
- Not ran: live dbt batch / warehouse count (environment has no local Postgres or `.venv-dbt`).

## Verdict

**approve-with-nits.** Safe design+code for the reopen; merge when required CI is green. Do not treat merge as
clearing the 72k rows — that still needs a timed local batch and a reported remaining count on #4305.
