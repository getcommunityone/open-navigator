---
pr: 3126
branch: fix/3107-home-kpis-left-panel
title: "fix(home): drilled state uses the national compact side panel, map counts move into the left panel"
author: jcbowyer
reviewed_at: 2026-12-10
reviewer: frontend-specialist subagent (read-only, Sonnet) and coordinator (Claude Opus 5.5)
verdict: approve-with-nits
---

# PR Review: fix(home): drilled state uses the national compact side panel, map counts move into the left panel

## Summary
On a wide screen, the home topic map's meeting-count pair now appears at the top of the left panel instead of above the map, on the national map and in a drilled state. The drilled "What happens next" rows use the same compact three-across grid as the national panel, with no box. The map keeps the pair as its screen-reader title, and phones are unchanged. Screenshots of national data centers, Alabama drilled and North Carolina drilled (Jobs and workforce) show the same layout in all three. One misplaced doc comment was found and fixed on the branch. The remaining nits are test gaps. Verdict: approve-with-nits.

## Scope of Change
- Files changed: 13 (+149 / -20 at review), plus this review file
- Areas touched: web_app, web_docs
- Commits: e31cef091 fix(home): drilled state uses the national compact side panel, map counts move into the left panel (#3107); a merge of origin/main; the bot review; the doc-comment fix
- Range reviewed: `origin/main...fix/3107-home-kpis-left-panel`

## CI Status
| Check | Status |
|---|---|
| Frontend Build | pending at writing (local `tsc --noEmit` + `npm run build` pass) |
| Documentation Build | pending at writing (local `npm run build` builds) |
| Backend Tests | pending at writing (no Python touched) |
| API Types | pending at writing (no API touched) |
| PR conventions | pending at writing |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean (UI layout and docs only).
- Fabricated data: clean. Every number comes from `nationalKpis` / `drilledKpis` (the map's own counts). The national third cell is an empty span, not a value. Literal numbers appear only in tests.
- Personal data: clean.
- Destructive data changes: clean (no data, SQL or cache changes).

## Strengths
- One slot (`map-kpi-slot`), threaded through the shared `buildTopicMapProps`, so all three home topic cards stay in step (#2717).
- Only one map layer is mounted at a time (`HomeStoryMap`), so there is exactly one portal and no duplicate pair.
- The two-line minimum label height and the fixed three-cell grid mean a hover changes only the numbers (#2630).
- The screen-reader title is kept, and the visible copy is `aria-hidden`, so screen readers hear the numbers once.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
None.

### 🔵 Nits / suggestions (Minor)
- `web_app/src/components/home/HomeTopicStoryCard.tsx`: `HomeStoryKpiSlot` went in between `HomeStoryDrill`'s doc comment and its function. Verified by reading the file. **Fixed on the branch** (the new component now sits above the old comment).
- The reviewer could not confirm from code alone that the map moves up with an sr-only title. Verified in the browser: the map's controls moved from about 253px to 190px from the top of a 1440×900 window.
- Test gaps (not fixed): `MapKpisInColumn`'s portal and the `kpisInColumn` condition (desktop with a slot, versus phone or no slot) have no render test. The suite uses static markup, which can't render portals. The browser check covers the path.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | #3107 has the four parts; branch `fix/3107-…`; `Closes #3107` |
| Conventional Commits | Yes | co-author trailer present |
| No fabricated data | Yes | scan clean |
| New Python in `packages/` | n/a | |
| dbt for transformations | n/a | |
| Naming / Keys / Calendar years | n/a | |
| Scope label matches filter | Yes | the pair and the rows name the same place as before |
| Match evidence on filtered tiles | n/a | |
| Chart title and legend (#1409) | Yes | ChartFrame keeps the title (sr-only on a wide screen) and the legend |
| Home numbers card stays (#2630) | Yes | every KPI row stays; a hover changes only the reading at the top |
| Docs | Yes | decision added to `web_docs/docs/development/site-look-and-navigation.md` |
| Tests | Yes | new tests for the column variant, the slot reaching both maps, the grid rows on a drill, and the boxless card |

## Test Coverage
`npx vitest run src/components/home`: 261 passed, 0 failed. `npx tsc --noEmit` and `npm run build` in `web_app` pass. `npm run build` in `web_docs` builds (its broken-link warnings are on other pages). ESLint on `src/components/home`: 27 problems, the same as `main`. Browser check on a worktree dev server against the local API.

## Verdict
approve-with-nits: nothing blocking. Merge once the required checks are green.
