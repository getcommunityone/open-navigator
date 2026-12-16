---
pr: 4095
branch: fix/4084-story-width-freeze
title: "fix(web_app): stop a story resize from retriggering the More below check"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: coordinator
verdict: approve-with-nits
---

# PR Review: fix(web_app): stop a story resize from retriggering the More below check

## Summary
A data story froze when its window went from phone width to desktop width because the "More below" line is rendered inside the column it describes. Showing the line was a mutation of that column, which scheduled another check, which added or removed the line again. This change ignores a mutation that is only that line, keeps the line out of the fold, and measures overflow without the line's own height. The regression test and a headless resize of the Duluth short-term rental story support the fix. Verdict is approve-with-nits: the resize observer still calls the check on every size change, which did not freeze the checked story.

## Scope of Change
- Files changed: 4 (+95 / -7)
- Areas touched: web_app, web_docs
- Commits: `33d4c5390` fix(web_app): stop a story resize from retriggering the More below check
- Range reviewed: `913a9151a..33d4c5390`

## CI Status
| Check | Status |
|---|---|
| Frontend Build | not read in this file; one status read follows the review push |
| Documentation Build | not read in this file; one status read follows the review push |
| Backend Tests | not read in this file; one status read follows the review push |
| API Types | not read in this file; one status read follows the review push |
| PR conventions | not read in this file; one status read follows the review push |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean. No keys, tokens, or cookies.
- Fabricated data: clean. The new numbers are column pixel heights in a unit test, not civic figures.
- Personal data: clean. No person, address, or account is stored or logged.
- Destructive data changes: clean. No cache, warehouse, or migration edits.

## Strengths
- The gate is one function, and both the "More below" observer and the column-fit observer use it.
- The overflow answer subtracts the line's own box, so showing the line cannot flip the decision.
- The fold selector keeps the line, so the fit does not hide it with `display: none`.
- The test fails when the line's own appearance triggers another check, which is the issue's regression.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
None.

### 🔵 Nits / suggestions (Minor)
- `web_app/src/components/stance/StoryScreenFrame.tsx`: the resize observer still calls `check` on every size change, including the size change from inserting the line. The mutation gate does not cover that path. Verified by reading the effect. A headless resize of the loaded Duluth story recovered to 45 frames in one second five seconds later, with "More below" showing, so this did not reproduce the freeze. A later oscillation would still be worth a guard like the one in `useScreenFit`.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Pass | Branch `fix/4084-story-width-freeze`. PR says `Closes #4084`. Issue has Problem, Done when, Contract, and Read first. |
| Conventional Commits | Pass | `fix(web_app): stop a story resize from retriggering the More below check` |
| No fabricated data | Pass | Scan above. |
| New Python in `packages/` | Pass | No Python added. |
| dbt for transformations | Pass | No SQL. |
| Naming | Pass | No new warehouse names. |
| Keys | Pass | No new public table. |
| Calendar years | Pass | No year column. |
| Scope label matches filter | Pass | No filter label change. |
| Match evidence on filtered tiles | Pass | No search tile change. |
| Docs | Pass | `topic-story-screens.md` notes that a resize does not keep rechecking the line. |
| Telemetry and logging | Pass | No new service or script logging. |
| Tests | Pass | `columnMoreBelow.test.ts` covers the gate, a content mutation, and the overflow answer with and without the line's box. |
| Shared libraries | Pass | No `packages/` change. |

## Test Coverage
`columnMoreBelow.test.ts` (4 tests) passed locally. `tsc --noEmit` passed. Headless Chrome loaded `/stories/short-term-rentals/minnesota?city=Duluth&screen=next-steps` at 390×844 on the branch's dev server, resized to 1400×950, and five seconds later produced 45 frames in one second with "More below" in the page. Resizing back to phone width still produced frames. The same story on the unfixed dev server did not finish the resize within 15 seconds. Scrolling a column to its end was not exercised in the browser; the unit test covers that measurement.

## Verdict
approve-with-nits. Nothing blocking. The resize-observer nit can wait.
