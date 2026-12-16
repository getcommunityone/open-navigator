---
pr: 3736
branch: feat/1982-jev-prefilter-pass
title: "feat(llm): ask the v4 screen's cheap prefilter before the full questions"
author: cloud worker 9 (Claude Code)
reviewed_at: 2026-12-15
reviewer: coordinator
verdict: approve-with-nits
---

# PR Review: feat(llm): ask the v4 screen's cheap prefilter before the full questions

## Summary
Adds the design-1.9 cheap first pass to the v4 Jev screen. Each episode is asked `items` and a reduced outcome per
proposition first, and only propositions that came up (or got no answer) get the full questions. Prefilter answers go
into a new bronze table so `no_item` isn't asked again, the dry run shows the expected saving from the pilot's
measured `no_item` share, and the known-answer harness gains a `prefilter` axis that catches false `no_item`. The code
paths are covered with the fake client, and nothing paid ran. Approve with nits.

## Scope of Change
- Files changed: 6 (+514 / -45)
- Areas touched: packages (llm), web_docs
- Commits: feat(llm): ask the v4 screen's cheap prefilter before the full questions
- Range reviewed: `origin/main..feat/1982-jev-prefilter-pass`

## CI Status
| Check | Status |
|---|---|
| Required checks | see PR checks on head commit |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data: clean. The 17.7% pass share is computed from the pilot's measured counts (779 / 4,403, issue #1982), labelled as such, and used only in a cost estimate.
- Personal data: clean. Requests still carry only the privacy-screened `ep.chunks`; the new table holds labels, not people.
- Destructive data changes: none. The new table is created with `CREATE TABLE IF NOT EXISTS`, never altered or dropped.

## Strengths
- A missing or unexpected prefilter answer sends the proposition on to the full questions, so the change can only lose a reading through a genuine `no_item`, and the harness bar targets exactly that.
- The prefilter request in the harness is built by the same `questions_for(full=False, public=False)` call the screen uses.
- `--no-prefilter` keeps the old one-step behaviour.
- Budget: tokens from a partly failed episode now count toward `--max-usd` (they were dropped before).

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- The design table described a *free* heuristic gate (no comment cue, vote or decision → cheap questions only). This PR follows the issue's wording instead: every episode gets the cheap pass first. Both the doc and the PR say so.
- `MAX_FALSE_NO_ITEM = 1` reuses the existing bar's tolerance (`MAX_FALSE_DIRECTIONAL`). A paid harness run should confirm it before the pilot.
- An item-present prefilter row with no reading yet (a stopped run) means the prefilter is asked again on re-run. It's cheap, but could be skipped later.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | `feat/1982-…`, `Closes #1982`; new bronze table named on the issue before the commit |
| Conventional Commits | ✅ | |
| New Python in `packages/` | ✅ | |
| dbt for transformations | ✅ | ingestion-side only; no SQL transformation in Python |
| GPU / paid compute | ✅ | nothing sent; paid runs still need the owner's yes |
| Docs | ✅ | design doc 1.9 and 3.2 |
| Tests | ✅ | 13 new tests; full `packages/llm/tests` 923 passed |
| Shared libraries | ✅ | `packages/llm` suite run before and after (904 → 923 passed) |

## Test Coverage
`pytest packages/llm/tests` on Python 3.11: 923 passed. Not run: any Jev call (paid).

## Verdict
approve-with-nits. Merge when the required CI is green. The PR itself starts no paid run.
