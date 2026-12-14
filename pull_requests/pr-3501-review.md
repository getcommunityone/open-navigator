---
pr: 3501
branch: fix/3497-left-column-merge
title: "fix(home): the left column names the question, shows the sides as a bar, and puts So far beside What happens next (#3497)"
author: jcbowyer
reviewed_at: 2026-12-13
reviewer: frontend-specialist subagent (read-only) and coordinator
verdict: approve-with-nits
---

# PR Review: fix(home): the left column names the question, shows the sides as a bar, and puts So far beside What happens next (#3497)

## Summary

The PR combines the owner's two left-column layouts. The sides row names its question and draws its two counts as a
thin bar in the map's colours. So far and What happens next sit side by side, and a row with no source reads "No votes
tracked yet". The same components serve the national and drilled columns, and both were checked on the local site.
Colours follow the restrict-question swap through the same `forColor` / `againstColor` fields as the swatches. No
number is invented. There are no blocking findings, and two nits were applied on the branch.

## Scope of Change

- Files changed: 11 code/docs + this review (web_app home components, hooks, utils, CSS, tests; one docs page)
- Areas touched: web_app, web_docs
- Commits: f23b06ed0 fix(home): …; merge of origin/main; the review nits and this file
- Range reviewed: `origin/main...HEAD`

## CI Status

| Check | Status |
|---|---|
| Required checks | Pending when written. Merge waits for green |

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: clean.
- Fabricated data: clean. The bar is drawn from the served speaker counts. The not-tracked words show no number.
  Test figures are stand-ins in tests only.
- Personal data: clean (aggregate counts and a question label).
- Destructive data changes: none (frontend only).

## Strengths

- Every new element is backed by real data and absent without it (the bar, the question line).
- #3481's decision (meetings behind the ⓘ) is kept. The doc records what was taken from each layout and what was left
  out, and why.
- Tests cover the bar's widths and colours, its absence cases, the cells rows, the columns and the not-tracked words.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

None that need a change. The reviewer noted that the column divider runs the full height of the taller column. That's
the divider the owner's compact layout shows, so it stays.

### 🔵 Nits / suggestions (Minor)

- `web_app/src/utils/homeOutcomes.ts`: "No meetings coming up tracked yet" read awkwardly. **Applied:** "No upcoming
  meetings tracked yet".
- ChartFrame (CLAUDE.md): the bar is a decoration of the counts row. It's `aria-hidden`, repeats the two numbers above
  it, and its key is their swatches. **Applied:** one line in `site-look-and-navigation.md` says so.
- `.home-kpi-row:last-of-type` now applies per group, so each column's last row loses its bottom rule. Verified in
  the screenshots: it looks cleaner in the grid, and the stacked layouts keep the group gap and heading.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first, four parts, story | ✅ | #3497; no story fit, on the triage story (Jira SCRUM-2305) |
| Branch / PR naming, Closes | ✅ | `fix/3497-left-column-merge`, `Closes #3497` |
| No fabricated data | ✅ | |
| Home numbers card stays (#2630) | ✅ | Every KPI row kept; only regrouped into columns |
| What happens next only upcoming (#3316) | ✅ | Groups unchanged |
| UX simple first / no colour without data | ✅ | The bar only with data; the badge and the extra bars left out |
| Map/chart takeaway + legend | ✅ | The bar is a row decoration keyed by the swatches (doc line) |
| Docs with the change | ✅ | `site-look-and-navigation.md` decision section |
| Conventional Commits | ✅ | |

## Test Coverage

New tests in `SidesKpiRow.test.tsx` (7), `homeOutcomes.test.ts` (1) and `HomeOutcomesScroller.test.tsx` (columns).
`vitest` on home, hooks, utils and the Home pages: 1,780 passed before merging main, with a rerun after the merge.
`tsc --noEmit` is clean. A visual check was done against the local API, national and `?state=AL`.

## Verdict

approve-with-nits: merge once the required checks are green.
