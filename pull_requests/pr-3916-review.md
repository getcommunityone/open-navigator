---
pr: 3916
branch: feat/3581-reason-words-dbt
title: "feat(dbt): meeting_reading_side carries pass2-v4 reason_words"
author: jcbowyer (cloud worker 5)
reviewed_at: 2026-12-16
reviewer: coordinator
verdict: approve
---

# PR Review: feat(dbt): meeting_reading_side carries pass2-v4 reason_words

## Summary
Second slice of #3581. `meeting_reading_side` reads the pass2-v4 `reason_words` from each kept side (gold only) and adds
`reason_words_served`, which the public view serves only when the words appear inside `quote_served`. The contract,
ODCS contract, privacy test, public projection and docs move together. It parses and compiles; it cannot be built here
without the warehouse, so it carries `hold: dbt rebuild` and waits for the owner's rebuild. Approve.

## Scope of Change
- Files changed: 8 (dbt model, schema.yml, ODCS contract, publish macro, singular test, two docs, this review)
- Areas touched: dbt_project / web_docs
- Commits: fb16fc8 feat(dbt): meeting_reading_side carries pass2-v4 reason_words
- Range reviewed: `origin/main..feat/3581-reason-words-dbt`

## CI Status
| Check | Status |
|---|---|
| Required checks | read on the head commit before any merge; the PR is on hold for a dbt rebuild in any case |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data: clean (no served numbers).
- Personal data: clean. The raw `reason_words` stays in gold; public gets only words that already sit inside the
  name-filtered `quote_served`, so a heard name cut to "First L." or a scrubbed phone or email in the quote makes the
  substring test fail and the served copy is null. Flagged turns and flagged sides are dropped before this, as before.
- Destructive changes: none.

## Strengths
- Cheapest provably safe rule: no second pass of the name-filter macros on a model with disk-space history (#3675).
- The singular test guards both the served rule and the absence of a raw column in `public`.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- Reason words that fall outside the served quote are never served. Acceptable by design (the prompt asks for the
  quote to carry the reason); worth measuring after the first v4 reads land.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | `feat/3581-…`, `Refs #3581` (a slice); the issue has the four parts |
| Conventional Commits | ✅ | co-author trailer present |
| No fabricated data | ✅ | |
| New Python in `packages/` | n/a | |
| dbt for transformations | ✅ | JSONB extraction in the mart, as for every other side field |
| Naming | ✅ | `state_code` and `state` kept |
| Keys | ✅ | grain and PK/FKs unchanged |
| Docs | ✅ | `meeting-reading-tables.md`, `side-reasons.md` |
| Tests | ✅ | singular dbt test extended |

## Test Coverage
`dbt parse`; `dbt compile` of the model and the test against an empty local Postgres, both compiled files parsed with
`pglast`; `python -m models.odcs --check` (179 current); `pytest packages/datamodels/tests
tests/test_dbt_preserve_views_940.py tests/test_provenance_798.py` 51 passed. `dbt ls --select meeting_reading_side+`
and `dbt build` were not run: the warehouse is not reachable from the cloud session. Downstream models read named
columns, so the two added columns do not change them.

## Verdict
approve. Merge only after the owner rebuilds `meeting_reading_side+` and runs `publish_public_serving`
(`hold: dbt rebuild`).
