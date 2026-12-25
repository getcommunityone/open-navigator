---
pr: 5331
branch: fix/5303-topic-sites-other-states-and-saved-town
title: "fix(web_app): use national scope for Other states and saved town on town pages (#5303)"
author: johncbowyer
reviewed_at: 2026-12-25
reviewer: claude-cli
verdict: approve-with-nits
---

# PR Review: fix(web_app): use national scope for Other states and saved town on town pages (#5303)

## Summary
The PR does two things on the topic-site pages. A section marked `national` (short-term rentals "Other states") now drops state and city from its links and from the page scope. The town-only sections (town, who-decides, ask, shelter, events and similar) now fall back to the reader's saved town when the address has no city. The logic sits in one new helper, `resolveSectionTown`, which `TopicSiteFrame`, `TopicSitePage`, `DataStory` and `TopicStory` all call. The change is small, the docs page is updated, and I found no blocking problem. There are two should-fix items. One is a state mismatch when the saved town is in a different state from the address. The other is that the page shows saved-town content while its own URL names no city. Two of the new tests are also weaker than they look. I ran no tests, per the repo's full-suite rule, and I could not see CI results from here.

## Scope of Change
- Files changed: 9 (+167 / -51)
- Areas touched: web_app (components, pages, topicSites), web_docs
- Commits:
  - `0638e35ba fix(web_app): use national scope for Other states and saved town on town pages (#5303)`
- Range reviewed: `origin/main...HEAD`

## CI Status
| Check | Status |
|---|---|
| Frontend Build, Documentation Build, Backend Tests, API Types | Not visible from this review. Confirm they are green on the latest commit before merging. |
| Local run | None. Full suites are not run here (`AGENTS.md`). A `tsc --noEmit` and `npm run test:changed` are still advisable before merge. |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** clean.
- **Fabricated data:** clean. The only literals are test fixtures (`Tuscaloosa`, `j1`, meeting counts 12 and 40) in `*.test.tsx`, not in a served path.
- **Personal data:** the saved town is read from `useSavedLocation()` and is used only to build links and scope in memory. It is not stored, logged or sent anywhere new. It does flow into the `useStoryScope` query, which is the same call the page already made for an address city. Clean.
- **Destructive data changes:** none. The PR touches no dbt, SQL or data files.
- **Privacy, neutrality and content safety:** no new copy on legislation, candidates or religion, and no third-party content surfaced. The new strings are the docs sentences only.

## Strengths
- One helper (`resolveSectionTown`) is shared by the frame, the tiles and the page scope, so the menu link and the page agree. That is what the issue asked for.
- `siteHref` handles `national` in one place: it drops `city` and the state slug, and keeps `section` and `layer`.
- Hook order is fine. `useSavedLocation()` is called unconditionally at the top of `DataStory` and `TopicStoryScoped`. In `TopicStoryScreens` it sits with the other top-level hooks, ahead of the later `useMemo`, so no hook is conditional.
- The docs page `web_docs/docs/development/topic-sites.md` is updated in the same PR, as `AGENTS.md` requires.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
1. **A saved town in another state wins on `names: 'town'` and `extra: 'town'` sections** (`web_app/src/topicSites/topicSites.ts`, `resolveSectionTown`).
   - The `names === 'town' || extra === 'town'` branch returns `saved` whatever `asked.stateCode` is. Other town sections check `!asked.stateCode || asked.stateCode === saved.stateCode`, but this branch does not.
   - Failure case: a reader whose saved town is Atlanta opens `/stories/license-plate-readers/alabama?section=town`, with a state and no city. The page scopes to Atlanta, GA, and the menu links to `/stories/.../georgia?city=Atlanta`. The address says Alabama and the page content says Georgia.
   - Verified by reading the function. There is no test for this case.
   - Fix: apply the same state-match guard to every saved-town fallback. When the states differ, return `null` so the page asks for a town in the address's state ("Choose a town for this page.").

2. **The page scope and the page URL no longer match** (`TopicSitePage.tsx` `pagePlace`, `DataStory.tsx` `scopeState/scopeCity`, `TopicStory.tsx`).
   - With a saved-town fallback, the content, scope label and `NextStepsPanel` show the saved town. The address still has no `?city=`. The same applies to share and copy-link output, which the repo's scope-label rule cares about ("scope label must match the active filter").
   - Failure case: reader A shares `/stories/x/alabama?section=town`. Reader B opens it and sees B's own saved town, or "Choose a town".
   - Verified by reading. `TopicSiteFrame` builds links from the resolved town, but the current page's own URL and `share` are not rewritten.
   - Fix: either `navigate(..., { replace: true })` to the resolved `?city=` once, or build `share` from `pagePlace`, and say in the docs that the address is canonical.

3. **One of the new tests would pass without the fix** (`TopicStorySite.test.tsx`, "uses the saved town…").
   - `expect(out).toContain('Tuscaloosa')` is satisfied by the menu label alone. `sectionLabel` already used `town`, which already fell back to the saved town on `main`.
   - The test does assert `not.toContain('data-testid="topic-site-pick-town"')`. That is the meaningful assertion, but add one that would fail on `main`, for example the scope label "Tuscaloosa, Alabama" or the `TopicSiteTown` content.
   - The `ask` and `shelter` cases only prove the pick-town prompt is absent, not that the data queries ran for Tuscaloosa.

### 🔵 Nits / suggestions (Minor)
1. **The "Other states" test is vacuous if the testid is missing** (`TopicStorySite.test.tsx`, first new test). `not.toMatch(/data-testid="topic-site-scope"[^>]*>[^<]*Alabama/)` passes whenever that attribute is absent from the markup. Add a positive `toMatch` on the National scope text in the same element, and assert that the page does not contain `Alabama`.
2. **The saved-town lookup is copied into four places** (`TopicSitePage`, `DataStory`, and `TopicStoryScoped` and `TopicStoryScreens` in `TopicStory.tsx`). Each repeats `placeToScope(useSavedLocation())` and `saved?.city ? {...} : null`. The `site && !site.section?.national ? resolveSectionTown(...)` block is duplicated three times as well. A small `useSiteTown(site, asked)` hook would keep them from drifting. Drift is the risk, since the issue is exactly "page and menu disagree".
3. **`national` drops the county as well, silently** (`DataStory.tsx` `scopeCounty`). That is probably intended, but the docs line says only "state or city". Name county there.
4. **`sectionNeedsTown` couples the helper to the `extra` values by string** (`topicSites.ts`). A new town-bound `extra` will silently miss the fallback. A per-section flag, or a typed set, would be safer.
5. **Unit coverage is thin** (`topicSites.test.ts`). It has one `siteHref` national case but no direct `resolveSectionTown` tests: the city in the address wins, the saved town fills in, a state mismatch, and no saved town. These are cheap, and they would have caught should-fix 1.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first, `Closes #` / branch name `<type>/<issue>-<slug>` | Pass | `fix/5303-topic-sites-other-states-and-saved-town`; the commit cites #5303. |
| Conventional Commit | Pass | `fix(web_app): …` |
| Docs with the change | Pass | `topic-sites.md` updated. Add the county note (nit 3). |
| No fabricated data | Pass | |
| Scope label matches the active filter | Partial | The label matches the resolved town, but the URL does not carry it (should-fix 2). |
| Hook rules (React) | Pass | All new hooks are unconditional. |
| Trends are shares | N/A | No trend claims. |
| Privacy (saved location not stored or logged) | Pass | |
| Tests for the behaviour change | Partial | Present, but the saved-town test and the "Other states" test are weaker than they appear (should-fix 3, nit 1). |
| New files outside `scripts/` | Pass | Nothing added there. |
| Neutral and information-only copy | Pass | |

## Test Coverage
- **Added:**
  - A frame test for town-only menu links with a saved town.
  - A `siteHref` national test.
  - Two `TopicStory` site tests: Other states and the saved-town fallback.
- **Gaps:**
  - No test for a saved town in another state (should-fix 1).
  - No unit tests for `resolveSectionTown`.
  - No test for `DataStory` with a national section.
- **Run locally:** none, per the repo rule against whole-suite runs. Before merge, run `npm run test:changed` in `web_app` and `npx tsc --noEmit`.

## Verdict
**approve-with-nits.** Nothing is blocking, and the change fixes the reported behaviour. Before or soon after merge:
- Guard the saved-town fallback with the state match for every town section (should-fix 1).
- Decide how the page address stays honest when a saved town fills in (should-fix 2).
- Strengthen the saved-town test so it fails on `main` (should-fix 3).
- Open an `action-item` issue for any of these that you defer, and link it from the PR.

---
_Follow-up applied in next commit on this branch: (1) applied state-match guard to all saved-town fallbacks in `resolveSectionTown`; (2) added direct `resolveSectionTown` unit tests and strengthened `TopicStorySite.test.tsx` assertions on `data-testid="topic-site-scope"`; (3) documented county drop and in-memory saved-town fallback in `topic-sites.md`._
