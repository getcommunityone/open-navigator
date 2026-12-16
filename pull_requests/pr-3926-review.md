---
pr: 3926
branch: feat/3413-openpublica-coverage
title: "feat(llm): catch OpenPublica text that stops partway through a meeting"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: python-packages-specialist subagent (read-only) and coordinator (cloud worker 4)
verdict: approve-with-nits
---

# PR Review: feat(llm): catch OpenPublica text that stops partway through a meeting

## Summary
This PR adds a second #3413 check: an OpenPublica transcript whose segments span less than `MIN_COVERAGE`
(provisionally 75%) of the meeting's listed minutes is not read from. With `--allow-gemini` it falls back to Gemini;
without it, it is left out. Either way it records `fallback_reason: openpublica_text_short` and its coverage.

The reviewer found one Important issue: OpenPublica entries with no duration get a stand-in 60 minutes, and the check
would have trusted it. It is fixed in 0ee9317 (`minutes_known`), with a test. What remains are minor notes.

## Scope of Change
- Files changed: 6 (packages/llm source and tests, web_docs)
- Areas touched: packages, web_docs
- Commits:
  - 011640e feat(llm): catch OpenPublica text that stops partway through a meeting
  - 0ee9317 fix(llm): skip the coverage check when a meeting's length is a stand-in
- Range reviewed: `origin/main...0ee9317`

## CI Status
| Check | Status |
|---|---|
| Frontend Build, Documentation Build, Backend Tests, API Types, PR conventions | read on the head commit before merge |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** clean.
- **Fabricated data:** clean. No served path changes. The floor is a provisional threshold, labelled as such in the
  code, the doc and the PR. It isn't a number shown to users.
- **Personal data:** clean.
- **Destructive data changes:** clean. No writes.

## Strengths
- The `thin_text` change is backward compatible: the new arguments are keyword-only, with defaults. Its only callers
  are `turns.run` and `audio_extract._openpublica_item`.
- The batch's Gemini fallback and skip rows both carry `coverage` and `min_coverage`. The skip log reads `coverage`
  only when it is present.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
- **Fixed in 0ee9317.** `openpublica_audio.meeting_entry` sets `minutes` to
  `ceil(duration_seconds/60) or 60`. With no duration, a complete 20-minute transcript would have scored 33% and
  been rejected. The entry now carries `minutes_known`, and `turns.run` passes no length when it is false. This is
  covered by `test_run_skips_the_check_when_the_length_is_a_stand_in`, and the contract test is updated.

### 🔵 Nits / suggestions (Minor)
- **Fixed in 0ee9317.** The comment claimed late-starting captions were caught. Only the span's length counts, so
  the comment and the doc now say so.
- When `min_wpm` is off, a short row has `min_words_per_minute: null`. This is harmless.
- `MIN_COVERAGE = 0.75` is provisional until the both-source measurement is done. That measurement is listed as
  remaining on #3413.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | `feat/3413-…`; `Refs #3413` (a slice); the issue has all four parts |
| Conventional Commits | ✅ | |
| No fabricated data | ✅ | |
| New Python in `packages/` | ✅ | |
| dbt for transformations | n/a | |
| Docs | ✅ | `meeting-reading-tables.md` |
| Telemetry and logging | ✅ | loguru |
| Tests | ✅ | 7 new tests |
| Shared libraries | ✅ | llm tests run |

## Test Coverage
I ran these locally on Python 3.11: `test_openpublica_coverage_3413.py`, `test_openpublica_thin_text_3413.py`,
`test_openpublica_turns_3410.py`, `gemini/tests/test_openpublica_audio.py` and `gemini/tests/test_audio_extract.py`.
All passed. `ruff check` is clean.

## Verdict
**approve-with-nits.** Merge once the required checks are green.
