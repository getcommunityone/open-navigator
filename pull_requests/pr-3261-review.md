---
pr: 3261
branch: fix/3255-pass2-side-recall
title: "fix(llm): read Pass 2 sides in windows and check resident recall (#3255)"
author: jcbowyer
reviewed_at: 2026-12-11
reviewer: coordinator
verdict: approve-with-nits
---

# PR Review: fix(llm): read Pass 2 sides in windows and check resident recall (#3255)

## Summary
Adds a sides-only Pass 2 that reads a stored transcript in ~20k-token windows with the sub-question list as the cached
prefix, merges one side per speaker and sub-question, runs the quote check once over all windows, and checks recall of
residents who mentioned a topic keyword. Below 80% the meeting fails and takes the Sonnet failed-check route. The CLI is
`python -m llm.claude.meeting_pass2 sides --from-stored`. Items, votes and summary carry over. No paid call was made.
Verdict: approve-with-nits.

## Scope of Change
- Files changed: 3 (packages/llm meeting_pass2.py, new test file, meeting-reading-tables.md)
- Areas touched: packages, web_docs
- Commits: one `fix(llm)` commit
- Range reviewed: `origin/main..fix/3255-pass2-side-recall`

## CI Status
| Check | Status |
|---|---|
| Required checks | read on the PR head before merge |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data: clean. The recall numbers come from stored transcripts and replies; test fixtures stay in tests.
- Personal data: clean. Names stay in bronze and the cache; the prompt asks for no sensitive traits and keeps the
  flag rules (minor, student, individual case), and flags from the earlier read are carried so a flagged speaker stays
  flagged in the new report.
- Destructive data changes: none. No warehouse write, nothing under `data/cache/` deleted.

## Strengths
- Quote check runs once on the combined answer, so a flag raised in one window covers the speaker in every window.
- Cost is bounded before any send (`--cap-usd` against windows x retries at the output cap, plus Sonnet when escalating).
- Offline tests for windows, merge, recall, retry, API stop, escalation, cap, report shape and loader compatibility.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
- `stg_meeting_pass2.is_latest_passed` partitions by `prompt_version`, so loading a v2 report next to the v1 one gives two
  latest rows per meeting. Filed as #3260; it must land before the reload in #3255. Verified by reading
  `dbt_project/models/staging/meetings/stg_meeting_pass2.sql`.
### 🔵 Nits / suggestions
- `meeting_pass2.py` grows by about 480 lines and now holds a runner; it could move to its own module later.
- Speaker labels are per transcript slice, so recall counts a returning speaker twice (stated in the docs).
- Existing ruff failures in other `claude/tests` files are not from this change.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Pass | `fix/3255-...`, `Closes #3255`; follow-up #3260 |
| Conventional Commits | Pass | co-author trailer present |
| New Python in `packages/` | Pass | nothing in `scripts/`; CLI is `python -m llm.claude.meeting_pass2` |
| dbt for transformations | Pass | no SQL or JSONB logic in Python |
| Docs | Pass | governed page `meeting-reading-tables.md` updated |
| Logging | Pass | loguru |
| Tests | Pass | 23 new regression tests |
| Shared libraries | Pass | full `packages/llm` suite run |

## Test Coverage
`packages/llm`: 1261 passed locally, 23 of them new, none needing the network. Ruff clean on the changed files.
The default `ask` (a real call through `audio_extract._claude_attempt`) is not exercised offline.

## Verdict
approve-with-nits. Nothing must change first.
