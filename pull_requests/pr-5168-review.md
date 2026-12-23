---
pr: 5168
branch: feat/5166-nav-orientation-labels-controls
title: "feat(nav): clarify page orientation, unify section names, and remove duplicate nav controls"
author: jcbowyer
reviewed_at: 2026-12-23
reviewer: frontend-specialist subagent (read-only) and coordinator (Claude Opus 5.5), with fixes in round 1
verdict: approve-with-nits
---

# PR Review: feat(nav): clarify page orientation, unify section names, and remove duplicate nav controls

## Summary

The PR makes it easier to tell where you are on the site:
- Home now has a real `<h1>`, and the `C1` home mark shows a clear active state (plus a `Home` caption on phones).
- `/how-it-works` and its guides get a `Home / How it works` breadcrumb.
- Section names match the approved top nav (target sitemap item A): `Topics / Stories`, `Maps / Explore`, `Your Town`.
- Header and footer links keep the town when you leave `/jurisdiction/*` or `/this-week/*`.
- Two pairs of controls that sat side by side are reduced to one.

The first version had one blocking problem. Removing the `Our Town Weekly` tab left town subpages with no visible link to the weekly edition: `Get Our Town Weekly` opens the subscribe box, not the edition. Round 1 (`ba2c4b749`) fixed that and an Important footer bug. Branch `main` was merged in (`f585a53aa`). With the fixes, the PR does what it claims and keeps items A–G. Verdict: approve-with-nits.

## Scope of Change
- Files changed: 32 (+288 / -105, excluding this review file)
- Areas touched: web_app, web_docs
- Commits:
  - `878d2cb92` feat(nav): clarify page orientation, unify section names, and remove duplicate nav controls
  - `7cb521ecf` docs(pr-5168): auto-write rubric review [skip review]
  - `ba2c4b749` fix(nav): keep the weekly edition one click away on town pages and refresh the footer's town place
  - `f585a53aa` Merge remote-tracking branch 'origin/main' into feat/5166-nav-orientation-labels-controls
- Range reviewed: `c109ecea0..f585a53aa`

## CI Status
CI was read on `878d2cb92`. It re-runs on the pushed head.

| Check | Status |
|---|---|
| Frontend Build (TypeScript + Vite) | pending at review time |
| Documentation Build (Docusaurus) | pass |
| Backend Tests (Python) | skipped (no Python changes) |
| API Types (OpenAPI -> TypeScript) | pending at review time |
| PR conventions (linked issue) | pass |
| Trusted author | pass |
| CodeQL / Analyze | pass |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data in a served path: clean. The changes are labels, headings, links and CSS. No numbers were added.
- Personal data / privacy: clean. The footer reads only the town's public place identity, which is already cached.
- Nonprofit and neutral: clean. There are no loaded words, and no pages about candidates, measures or giving.
- Destructive or bulky data changes: clean.

## Strengths
- `MapDrillBar` keeps `← United States map` for every real `map_state` drill. In all three home cards, `mapOnly = mapDrill.state != null`. The button is hidden only when the state comes from `?state=`. There, the header's National toggle (`searchForScope`, `headerPlace.ts`) clears the scope, and a county that is open keeps its own "Show all of <state>" button.
- Home ends up with exactly one `<h1>`. The three headings are inside `HomeDataStories` and only one of them renders at a time, and `HomeHero` returns null.
- `carriedPlace(…, pagePlace)` sits behind the URL's place. It reads only the place cached for the current `/jurisdiction/:id` or `/this-week/:id`, so another town's place can't leak in.
- The governed docs changed in the same PR.

## Findings
### 🔴 Blocking (Critical)
- **Fixed in `ba2c4b749`.** `web_app/src/utils/townPaths.ts:63` removed the `Our Town Weekly` tab. After that, `TownMasthead` had no link to `/this-week/:id` on any town page. The PR's own test asserted `not.toContain('/this-week/')` for the default `weekly=true` case.
  - `Get Our Town Weekly` (`TownLayout.tsx:130`) points to `/jurisdiction/:id#get-weekly`, the subscribe box.
  - `TownFollow` shows "View this week's edition" only on the front page (`kind="weekly"`). The Events, News, Schools and Public Safety subpages use `kind="follow"`, which has no edition links.
  - Readers on those pages lost the edition, which this rubric says not to remove.
  - **Fix:** `TownMasthead` now shows a plain "Read the latest edition" link to `/this-week/:id` beside `Get Our Town Weekly` when the town has editions. It uses the existing `weekly` prop, so that prop is no longer dead. It sits in the actions row, so the tab row stays short. `town.test.tsx` asserts the link exists and that it is not in the tab nav. `your-town-pages.md`, `weekly-edition-design.md` and `top-navigation-decision.md` now describe this.

### 🟡 Should fix (Important, non-blocking)
- **Fixed in `ba2c4b749`.** `web_app/src/components/SiteFooter.tsx:115` read the town place once with `queryClient.getQueryData`. The header's `useQuery` fills that cache after the footer's first render. On a town page opened directly, the footer's links and Newsletters link stayed without the town until the next navigation. The PR's test pre-seeded the cache, so it couldn't catch this.
  - **Fix:** the footer now subscribes through `useSyncExternalStore` on `getQueryCache().subscribe`, and still works without a QueryClient provider.
  - The repo has no DOM test environment, so a source-level guard test checks the subscription, the same way `PageClose.test.tsx` does.

### 🔵 Nits / suggestions (Minor)
- Section names are still not the same everywhere:
  - `routes.json` `/stories` title `All data stories` (the prerendered title; at runtime the page now sets `Topics / Stories`)
  - `storyNav.ts:86` `All data stories`
  - `TopicStory.tsx:1037`, `HomeV9.tsx:435` and `TownFrontPage.tsx:438` `All data stories →`
  - `SearchStart.tsx` / `plainNames.ts` `Explore community data`
  - `routeMeta.ts:128` breadcrumb `Data stories`

  These are wording choices for the UX lane (Antigravity). Change them together with their tests (`storyNav.test.ts`, `routeMeta.test.ts`).
- In `site-navigation.md`, the `/stories` title row now says `| CommunityOne`, while the other rows say `| CommunityOne Navigator`.
- In `MapDrillBar.tsx`, `hasCounty` checks only the URL. If a county isn't in the shapes, an empty `Where the map is` nav can render for a moment, until `MapCountyOpen` clears the parameter.
- `town.test.tsx` passes `{ weekly: true }` to `townTabs`, which now ignores `weekly`. It still type-checks because `TownTab` options keep the field.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | Branch `feat/5166-…`, `Closes #5166`, and the issue has all four parts and `Story: CORE-4.2` |
| Conventional Commits | ✅ | Every commit |
| No fabricated data | ✅ | Scan clean |
| New Python in `packages/` | n/a | No Python |
| dbt for transformations | n/a | |
| Naming | n/a | |
| Keys | n/a | |
| Calendar years | n/a | |
| Scope label matches filter | ✅ | The place now carries from town pages too, and the footer updates when the place loads |
| Match evidence on filtered tiles | n/a | |
| Docs | ✅ | Three governed pages in the PR, three more updated in round 1 |
| Telemetry and logging | n/a | |
| Tests | ✅ | Each change has a test that fails without it, including the round-1 fixes |
| Shared libraries | n/a | |
| Owner nav decisions (sitemap A–G, top-navigation-decision) | ✅ | Labels match A. Sign in stays authentication-only (E). Topic pills untouched (B). Home map untouched (C). Town Top stories + Coming up layout kept (D) |

## Test Coverage
Run locally in the PR worktree after round 1 and the merge of `main`:
- `tsc --noEmit`: pass.
- `eslint` on the touched files: 0 errors, 4 `react-refresh` warnings that were already there.
- `vitest run`, full suite: 4,041 / 4,041 tests passed (1,639 suites).
- Before the fixes, the changed test files plus the nav tests passed (128 tests).
- The Docusaurus build passed in CI on `878d2cb92`. Round 1 changed only Markdown prose (no new links).

## Verdict
**approve-with-nits.** The blocking problem (no weekly-edition link on town subpages) and the Important footer bug are fixed on the branch. The nits can follow in the UX lane. The PR can merge once the required checks are green on the latest commit.
