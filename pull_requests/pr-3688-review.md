---
pr: 3688
branch: fix/1678-one-screen-name
title: "fix(stories): name each screen once on the progress bar (#1678)"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: coordinator, against the rubric, AGENTS.md and CLAUDE.md; the automated stub is replaced by this review
head_sha: 71367a6cedc56f015fdd303905de4e14f798de98
verdict: approve-with-nits
---

# PR Review: fix(stories): name each screen once on the progress bar (#1678)

## Summary

On a wide screen each progress segment now shows its screen name, and that name is not repeated in the bar or in the box above the headline. A phone keeps the box, because the segments are not drawn there. A column that still scrolls shows a thin scrollbar and a "More below" line, and the pinned screen leaves room under the figure so the fixed Next does not cover it. A large wheel still moves only to the next screen. No Critical or Important findings.

## Scope of Change

- Files changed: 5 (+122 / −10)
- Areas touched: web_app, web_docs
- Commits: `407385814` fix(stories): name each screen once on the progress bar (#1678); `71367a6ce` merge origin/main
- Range reviewed: `origin/main..71367a6ce`

## CI Status

| Check | Status |
|---|---|
| Frontend Build | in progress at review time |
| Documentation Build | in progress at review time |
| Backend Tests | in progress at review time |
| API Types | in progress at review time |

Local `npx tsc --noEmit` passed before the pull request. Merge waits on the required checks.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: clean. The diff is CSS, two React components, one test, and a docs section.
- Fabricated data: clean. No counts, dollars, or stand-in figures were added. The page still reads the live story responses.
- Personal data: clean. No names, addresses, or logs were added.
- Destructive data changes: clean. No warehouse, cache, or delete.

## Strengths

- The phone keeps one visible screen name (the box) and one fixed Next. The inline Next buttons stay hidden.
- The progress names are the short screen words already used as the accessible names, so the visible label and the button name match.
- The scrollbar and the Next clearance are scoped to the pinned and snap story columns.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

None.

### 🔵 Nits / suggestions (Minor)

- `StoryScreenFrame.tsx`: the effect that copies the column nodes into state has no dependency list, so it runs after every render. React bails out when the nodes are the same. A dependency on the headline would be enough for the "More below" remeasure, which already has its own observer.
- The faint end-of-screen word (`stance-word`) still draws the screen name. The December 4 note named the bar and the box, and the scroll animation reads `.stance-word`, so this pull request leaves it. It is not a second label in the bar.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Pass | Branch `fix/1678-one-screen-name`. Body says `Closes #1678`. The issue has Problem, Done when, Contract, and Read first. |
| Conventional Commits | Pass | `fix(stories): ...` |
| No fabricated data | Pass | Scan clean. |
| Docs | Pass | `topic-story-screens.md` records the name, the scrollbar, and the Next clearance. |
| Tests | Pass | `storyNav1678.test.tsx` checks the segment names and the CSS. |
| Home numbers card | Pass | Not touched. |
| Scope / match evidence | Pass | No filter or tile change. |

## Test Coverage

- `storyNav1678.test.tsx`: segment text for Overview, Coming up, and Who spoke up; pinned padding `88px`; thin scrollbar; wide-screen hiding of the repeated name.
- `MapCardSlot.test.tsx` still passes.
- Browser on the local API: 1440×900 showed 16 names, hid the bar word and the box title, reported `scrollbar-width: thin`, and a 2400px wheel went from Overview to Coming up only. 390×844 showed the box title and one fixed Next.

## Verdict

approve-with-nits. Nothing must change before merge.
