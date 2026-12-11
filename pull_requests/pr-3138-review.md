---
pr: 3138
branch: fix/3134-drop-meetings-row
title: "fix(home): drop the Meetings row from What happens next"
author: jcbowyer
reviewed_at: 2026-12-10
reviewer: frontend-specialist subagent (read-only, Haiku) and coordinator (Claude Opus 5.5)
verdict: approve-with-nits
---

# PR Review: fix(home): drop the Meetings row from What happens next

## Summary
Removes the Meetings row from the home page's "What happens next" rows and phone strip, as the owner asked, because the meeting count now opens the left panel (#3107). It also removes the caption-facts read and the `hideMeetingsCount` prop, which only served that row. The rows AGENTS.md keeps (#2630) all stay. Loading, error and retry logic is intact. The browser shows six rows, three to a line, nationally and in a drilled state. Verdict: approve-with-nits.

## Scope of Change
- Files changed: 5 (web_app 4, web_docs 1), plus this review
- Areas touched: web_app, web_docs
- Commits: bd40e192c fix(home): drop the Meetings row from What happens next (#3134); the bot review; the docs wording and this review
- Range reviewed: `origin/main...fix/3134-drop-meetings-row`

## CI Status
| Check | Status |
|---|---|
| Frontend Build | pending at writing (local `tsc --noEmit` passes) |
| Documentation Build | pending at writing |
| Backend Tests | pending at writing (no Python touched) |
| API Types | pending at writing (no API touched) |

## Scans (secrets, fabricated data, personal data, destructive data changes)
All clean: a removal of UI code, with no data, SQL, secrets or personal data.

## Strengths
- Removes the row together with the query and the prop that existed only for it, so no dead code is left behind.
- The county hover still never shows state figures in the rows.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- `web_docs/docs/development/site-look-and-navigation.md`: "a phone's headline already gives the count" was loose; the count can be in the line under Start instead (#2740). **Fixed on the branch.**
- `HomeOutcomesScroller.test.tsx`: the `Meetings` undefined assertion overlaps the length-6 check. Kept as an explicit statement of the rule.
- `HomeShapeMap.tsx` still publishes the county's `meetings` on hover. Verified it is still used by `homePlaceHover.ts` to tell hovers apart, so it is not dead.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | #3134 has the four parts; branch `fix/3134-…`; `Closes #3134` |
| Conventional Commits | Yes | co-author trailer present |
| No fabricated data | Yes | |
| Home numbers card stays (#2630) | Yes | every listed row stays; Meetings was not one of them |
| Docs | Yes | decision added in the same PR |
| Tests | Yes | row-order and county tests assert there is no Meetings row |

## Test Coverage
`npx vitest run src/components/home src/pages`: 285 passed, 0 failed. `npx tsc --noEmit` passes. ESLint on the changed files matches `main` (2). Browser check on a worktree dev server.

## Verdict
approve-with-nits: merge when the required checks are green.
