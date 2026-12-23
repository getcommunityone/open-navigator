---
pr: 5181
branch: feat/5177-unify-inner-nav
title: "feat(nav): unify inner-page breadcrumbs and simplify mobile sub-navigation"
author: jcbowyer
reviewed_at: 2026-12-23
reviewer: frontend-specialist subagent (read-only) and coordinator (Claude Opus 5.5)
verdict: approve-with-nits
---

# PR Review: feat(nav): unify inner-page breadcrumbs and simplify mobile sub-navigation

## Summary
The PR gives Your Town, Topics / Stories, Search and How it works one shared `PageBreadcrumb` that starts at Home and
carries `?state=&city=`. The Stories and Search crumbs carry the place, so one click widens a city to its state. The PR
also puts the phone town tabs on one row that scrolls sideways, trims the phone Search header, and removes the count
headings that repeated each result tab. That makes getting around the site better, and every control it removed is
still reachable another way. The review found two blocking problems and one CI failure. All three are fixed on this
branch:
- The PR renamed the section `Stories`, which broke the rule that section names match the top nav.
- On phones, Search could be left with no Filters button.
- Frontend Build failed on a stale guard test.

With the fixes, the verdict is approve-with-nits.

## Scope of Change
- Files changed: 19 (+~400 / −~290, excluding this review file)
- Areas touched: web_app, web_docs
- Commits:
  - `786310c62` feat(nav): unify inner-page breadcrumbs and simplify mobile sub-navigation
  - `5ca66c13d` docs(pr-5181): auto-write rubric review [skip review]
  - `b5a15d465` fix(nav): keep the Topics / Stories name and the phone Filters button (#5177)
  - `6b3753d44` test(stories): check the breadcrumb drops map_state instead of the removed place setter (#5177)
- Range reviewed: `c4b3566ec..6b3753d44`

## CI Status
| Check | Status |
|---|---|
| Frontend Build (TypeScript + Vite) | ❌ on `5ca66c13d` (`placeResetsMapDrill.test.ts`); fixed in `6b3753d44`, re-running |
| Documentation Build (Docusaurus) | ✅ on `5ca66c13d`; re-running |
| Backend Tests (Python) | skipped (no Python changed) |
| API Types (OpenAPI → TypeScript) | ✅ |
| PR conventions (linked issue) | ✅ |
| Trusted author | ✅ (owner) |
| CodeQL | ✅ |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** clean. The pre-commit secret hooks passed on both fix commits.
- **Fabricated data:** clean. No numbers were added. The removed headings showed real `type_totals`, and those same
  counts still show in the tab chips and the `totalLabel` heading.
- **Personal data / privacy:** clean. Navigation only.
- **Nonprofit and neutral:** clean. No new words about positions, candidates or measures.
- **Content safety:** not applicable. No third-party content path changed.
- **Destructive data changes:** clean.

## Strengths
- One breadcrumb component replaces three hand-built ones, with `aria-label="Breadcrumb"` and a single
  `aria-current="page"`.
- Scope moves with the URL. The Search crumbs are built with `patchSearch`, so `q`, `types` and other filters stay, the
  page number resets, and the state crumb really widens the query. The Stories crumbs widen city → state → national.
- How it works now carries the place through its guide, "more" and action links.
- Phone town tabs on one row with the existing scroll-edge fade, and the active tab scrolls into view.

## Findings
### 🔴 Blocking (Critical) — all fixed in `b5a15d465` / `6b3753d44`
1. **The section name stopped matching the top nav.** `web_app/src/pages/DataStories.tsx`,
   `howitworks/guides.tsx`, `data/seo/routes.json` and `top-navigation-decision.md` were changed.
   - The header (`SiteHeader.tsx:340`), the phone bar (`PhoneNav.tsx:18`) and the footer (`footerLinks.ts:9`) all still
     say `Topics / Stories` (item A).
   - The PR headed the page `Stories · <scope>`, set the document title to `Stories`, renamed the guide
     `How to use Stories`, and deleted the governed rule "Section titles and footer links match the top nav (#5166)"
     from `top-navigation-decision.md`.
   - Fix: the page, crumb, title and guide use `Topics / Stories` again, and the rule is back in the decision doc.
     The real problem was the old unlinked eyebrow, which stays removed. `PageBreadcrumb` now separates levels with
     `›`, so `Home › Topics / Stories › Alabama › Tuscaloosa` doesn't read as five levels.
2. **Phones could lose the Filters button.** `web_app/src/pages/UnifiedSearch.tsx`.
   - The header Filters button became `hidden sm:flex` whenever results were showing.
   - Its replacement beside Sort renders only inside `{tabCountsData && …}`.
   - So on the Local laws tab (`?tab=legislation`, where `NO_ROWS` stands in for results and no counts row renders),
     and while the counts call is slow or failed, a phone had no Filters button at all.
   - Verified: the new test fails on the PR's code (`expected true to be false` for `?tab=legislation&state=AL`) and
     passes with the fix.
   - Fix: `showResultsHeaderFiltersInline` now also needs `tabCountsData`.
3. **CI: Frontend Build failed.** `src/utils/placeResetsMapDrill.test.ts` read DataStories' `applyPlace` setter
   (#2337), which the PR removed.
   - The behaviour still holds: the crumbs are built from the place alone, so they carry no `map_state`.
   - Fix: the guard now checks the rendered crumbs on a page opened with `map_state=GA` (`DataStories.test.tsx`).

### 🟡 Should fix (Important, non-blocking)
None left.

### 🔵 Nits / suggestions (Minor)
- `TownLayout.tsx` builds its Home link with its own rule: no `city` for counties. The header uses `pagePlaceOf()`
  (`utils/headerPlace.ts`), which does give counties a `city`. Reusing `pagePlaceOf` would keep both "back home" links
  on one rule.
- `SearchResultTabsMobile` dropped its prev/next chevrons. Touch, swipe and keyboard focus still reach every tab, but a
  mouse user below `lg` has only the fade and `pr-8` as a cue. This matches the town tabs (#4568), so it is acceptable.
- The Stories state crumb drops a `county` param that `scopeQuery` would carry. The page doesn't read `county`, so it
  has no effect today.
- The News tab heading lost its "· Tuscaloosa / · National" suffix. The scope is still named by the breadcrumb and the
  header place, so the scope-label rule holds.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | `feat/5177-…`, `Closes #5177`, and the issue has all four parts plus `Story: CORE-4.2` |
| Conventional Commits | ✅ | All four commits; co-author trailers on the agent fixes |
| No fabricated data | ✅ | Counts still come from `type_totals` |
| New Python in `packages/` | n/a | |
| dbt for transformations | n/a | |
| Naming / Keys / Calendar years | n/a | |
| Scope label matches filter | ✅ | The crumbs move with the URL and the API query; the Stories heading keeps the scope label |
| Match evidence on filtered tiles | n/a | |
| Docs | ✅ | Four governed pages updated in the same PR and corrected to the restored naming |
| Telemetry and logging | n/a | |
| Tests | ✅ | `PageBreadcrumb.test.tsx`, Stories, Search, Town and How it works tests, plus regression tests for both fixes |
| Shared libraries | n/a | |
| Owner navigation decisions (A–G, `top-navigation-decision.md`) | ✅ after fix | A: nav label kept and section titles match. B, G: untouched. Nothing a reader needs was removed: the Back to home button became the Home crumb, All of Alabama became the state crumb, and the counts stay in the tab chips |

## Test Coverage
Run locally in the PR worktree (`/home/developer/projects/on-5177`):
- `npx tsc --noEmit`: clean.
- `vitest` on PageBreadcrumb, `components/search`, DataStories, UnifiedSearchStateFilter, `howitworks`, `pages/town`,
  navActive and SiteHeader: 134 passed after the fixes.
- `vitest` on footerLinks, qualityPagesAdminOnly, Corrections, PartnersPage and TextAlerts: 22 passed.
- `vitest` on placeResetsMapDrill and DataStories: 8 passed.
- `eslint` on the changed files: only the existing `react-refresh` warning in `guides.tsx`.
- The Filters regression test was checked against the PR's original code, where it fails.

## Verdict
**approve-with-nits.** The three blocking items are fixed on the branch. Merge once the required checks pass on the
latest commit.
