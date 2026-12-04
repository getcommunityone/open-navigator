---
pr: 1747
issue: 1641
branch: fix/1641-persist-jev-middle-band
title: "fix(scrapers): a Jev answer in the middle band is stored, so --llm runs don't pay for it again"
author: jcbowyer
reviewed_at: 2026-12-04
reviewer: coordinator (Claude Fable 5.2, nightly self-patch run); the author of the change, so not an independent read
verdict: approve-with-nits
---

# PR Review: fix(scrapers): a Jev answer in the middle band is stored, so --llm runs don't pay for it again

## Summary

`classify_channel_purpose.py --llm` threw away a Jev answer that fell between its two thresholds, so every later run
paid to ask about the same channels again. The PR stores that answer as a `jev` row with both flags NULL, which the
existing "already paid" lookup then skips. The change is a dozen lines in the Jev pass plus a count; the lookup, the
upsert and the junk gate are unchanged. Tests show the second run makes no call. Nothing blocks. The upsert was not
run on Postgres, and one sibling path (the junk re-check) keeps re-asking and is called out, not fixed.

## Scope of Change

- Files changed: 4 (+135 / -5), plus this review file
- Areas touched: packages (scrapers), dbt_project (source descriptions only), web_docs
- Commits: 4fd963e fix(scrapers): a Jev answer in the middle band is stored, so --llm runs don't pay for it again
- Range reviewed: merge base with `main` (9ce0f3f)..4fd963e

## CI Status

| Check | Status on 4fd963e |
|---|---|
| Frontend Build (TypeScript + Vite) | running when this was written |
| Documentation Build (Docusaurus) | pass |
| Backend Tests (Python) | running when this was written |
| API Types (OpenAPI -> TypeScript) | running when this was written |
| PR conventions (linked issue) | pass |

Local, on 4fd963e: `REQUIRE_DB_TESTS=1 python -m pytest -q -p no:cacheprovider` 3939 passed, 82 skipped (main: 3934
passed, 82 skipped), which includes `packages/scrapers/tests`. `python -m models.odcs --check`: 127 contracts current.
`ruff check` on the two changed Python files: 41 findings, the same 41 as on `main`. dbt was not run (descriptions
only; no warehouse here).

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: clean.
- Fabricated data in a served path: clean. The stored probability is the one Jev returned; nothing is invented. The
  0.5 in the tests is a stand-in client's answer and stays in `tests/`.
- Personal data, privacy and data ethics: clean. The classifier reads channel and video titles of channels matched to
  governments and judges only whether a channel is a government's. No person is tagged.
- Destructive or bulky data changes: clean. No table is changed outside the classifier's own upsert, and none was
  written in this run.

## Strengths

- The fix reuses what was there: `load_paid_verdicts` already skips `jev` rows and `write_back` already refuses to let
  a heuristic row replace a paid one, so the stored answer survives the next run with no SQL change.
- NULL/NULL `jev` rows are not a new shape: the junk re-check already writes them ("junk cleared"), and the gate in
  `int_event_youtube__jurisdiction_resolved` drops a channel only on `is_junk IS TRUE OR is_government IS FALSE`.
- A failed call (no probability) stores nothing, so an outage does not mark channels as answered. Tested.
- The tests run `classify` twice over a stand-in table that applies the upsert's rule, which is the issue's own check
  ("a second run makes 0 Jev calls").

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

1. **The upsert was not run on Postgres.** The stand-in table restates `write_back`'s `ON CONFLICT ... WHERE` rule in
   Python. The SQL is unchanged and the same row shape is already written by the re-check, so the risk is low, but a
   `db` test with the table in `tests/db/seed.sql` would prove it. Not added: the classifier connects with psycopg2
   and the seeded fixture serves asyncpg routes, so it is more than this fix.
2. **The junk re-check still re-asks its own middle band.** With `--llm --recheck-junk`, a heuristic-junk channel
   whose answer falls between the non-government threshold (0.15) and the clear threshold (0.5) stores nothing
   (`recheck_junk_verdict` returns `None`) and is asked again each run. Storing NULL/NULL there would lift the junk
   flag, so it needs a decision (for example a `jev` row that keeps `is_junk = TRUE`). Out of #1641's scope; said in
   the PR body, and it should become its own issue.

### 🔵 Nits / suggestions (Minor)

1. `confidence` means P(government) on an undecided row, P of the verdict on a decided one (`1 - p` for junk). The
   column description now says so.
2. The gemini provider path is unchanged: `_llm_verdict` returning `None` still stores nothing. #1641 is about Jev,
   the default.
3. An undecided `jev` row stays undecided if the thresholds are later changed; `--readjudicate` is the way to re-ask.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Branch `fix/1641-persist-jev-middle-band`; `Closes #1641`; the issue has the four parts |
| Conventional Commits | Yes | `fix(scrapers): ...` with the co-author trailer |
| No fabricated data | Yes | Scan clean |
| New Python in `packages/` | Yes | Change inside `packages/scrapers`; nothing in `scripts/` |
| dbt for transformations | Yes | No SQL logic added in Python; entity judgement stays where it was |
| Keys, naming | n/a | No schema change (the issue's contract) |
| Docs | Yes | `development/transcript-inclusion.md`; source column descriptions in `_staging.yml` |
| Telemetry and logging | Yes | loguru, unchanged |
| Tests | Yes | 2 tests failed before the fix; 6 added in all |
| Shared libraries | Yes | `packages/scrapers/tests` and the full suite ran |

## Test Coverage

Covered: the stored row's flags, method, confidence and reason; counts; a second run making no call; `--readjudicate`
asking again; a failed call being retried; the re-check's middle band unchanged. Not covered: the upsert on Postgres,
and a real Jev call.

## Verdict

approve-with-nits. Nothing must change first. The owner merges.
