---
pr: 3668
branch: fix/2697-home-card-heading
title: "fix(home): darken the numbers card heading (#2697)"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: coordinator, against the rubric, AGENTS.md and CLAUDE.md; the automated stub is replaced by this review
head_sha: bd5f067d62ae67dc9bb0a8f14c0625a560a0aa1f
verdict: approve
---

# PR Review: fix(home): darken the numbers card heading (#2697)

## Summary

The numbers card's "What happens next" and "So far" headings were already 14px and still `#44403c`. This sets them to `#1c1917`. The card and its eight KPI rows stay. The wordmark, the removed rank bars and the phone first screen were checked on current main and left as they are. No Critical or Important findings.

## Scope of Change

- Files changed: 4 (+32 / −3)
- Areas touched: web_app, web_docs
- Commits:
  - 8f3254dd1 `fix(home): darken the numbers card heading (#2697)`
  - 11ff77488 merge of origin/main (no extra product diff)
  - bd5f067d6 automated stub review, replaced by this file
- Range reviewed: `origin/main...bd5f067d6` (four files: the stylesheet, HomeV9, the regression test, the change note)

## CI Status

| Check | Status |
|---|---|
| Frontend Build | running at review time; merge waits until it is green |
| Documentation Build | running at review time; merge waits until it is green |
| Backend Tests | running at review time; merge waits until it is green |
| API Types | running at review time; merge waits until it is green |

Local equivalents passed before the PR: `npx tsc --noEmit`, `npm run build` in `web_app` and `web_docs`, and the home vitest folder (40 files, 451 tests).

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets / credentials: clean. The diff is CSS, a source-text test and a change note.
- Fabricated civic numbers: clean. No counts were added. The change note does not invent a meeting total.
- Personal data: clean.
- Destructive data changes: clean. No deletes, no warehouse changes.

## Strengths

- The numbers card and its rows are untouched. Only the heading colour and the size already required by the issue move.
- The regression test reads the stylesheet, so a return to the grey 12px rule fails it.
- The change note says what a reader sees and records the checks that were already true (wordmark, rank bars, phone first screen).

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

None.

### 🔵 Nits / suggestions (Minor)

None.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Pass | Branch `fix/2697-home-card-heading`. PR says `Closes #2697`. The issue has Problem, Done when, Contract and Read first. |
| Conventional Commits | Pass | `fix(home): …` with a co-author trailer. |
| No fabricated data | Pass | Scan above. |
| New Python in `packages/` | Pass | No Python. |
| dbt for transformations | Pass | No SQL. |
| Naming | Pass | No new columns. |
| Keys | Pass | No models. |
| Calendar years | Pass | No year fields. |
| Scope label matches filter | Pass | The heading still includes the place name from the card. |
| Match evidence on filtered tiles | Pass | No filtered tiles. |
| Docs | Pass | One change note under `web_docs/docs/guides/data-stories-changes/`, kebab-case, with frontmatter. |
| Telemetry and logging | Pass | No new service or script. |
| Tests | Pass | `round35Heading.test.ts` fails if the heading rule loses 14px or `#1c1917`. |
| Shared libraries | Pass | No package change. |
| Home numbers card | Pass | Rows stay. Browser listed all eight eyebrows. |

## Test Coverage

`round35Heading.test.ts` asserts the component rule and the home-page rule. The home folder's 451 tests passed. Browser check on Alabama data centers: heading computed to 14px `rgb(28, 25, 23)`; phone 390×844 and 375×667 kept the count headline inside the first screen and the map top at 32% and 40% of the height.

## Verdict

approve. Merge once the four required checks are green and the branch is mergeable.
