---
pr: 5147
branch: feat/5143-approved-ae-top-nav-signin-footer
title: "feat(nav): adopt approved A/E top nav, Sign in menu, matching phone bar, and footer links"
author: jcbowyer
reviewed_at: 2026-12-23
reviewer: Claude Opus 5.5 (coordinator) with a read-only frontend-specialist subagent (Sonnet)
verdict: approve-with-nits
---

# PR Review: feat(nav): adopt approved A/E top nav, Sign in menu, matching phone bar, and footer links

## Summary
The PR puts the owner's approved navigation (target sitemap items A and E, with B kept) on the site. Desktop and the phone
bar now show the same four links in the same order: Your Town, Topics / Stories, Maps / Explore and Search. The account
button reads "Sign in" and lists only sign-in providers. Newsletters, Your alerts and Chat & Contact move to the footer,
and the duplicate topic pill row on `/stories` is gone. It improves getting around the site. Explore was hidden inside
the account menu and is now a top link. The phantom "Home" mark from the hidden phone bar is gone. Every remaining
destination is still reachable. One gap was found: a signed-out reader can no longer reach the story sound switch,
which is logged as #5158. The footer carried the place differently from the header; this review fixed that on the
branch. Nothing is blocking, so the verdict is approve-with-nits.

## Scope of Change
- Files changed: 15 in the original commit (+231 / -223), plus a review-fix commit (3 files, +24 / -5) and this file
- Areas touched: web_app, web_docs
- Commits:
  - 2f5d4c40e feat(nav): adopt approved A/E top nav, Sign in menu, matching phone bar, and footer links
  - a5bc42dda docs(pr-5147): auto-write rubric review [skip review] (superseded by this file)
  - review fix: fix(nav): footer carries the same place as the header (#5143 review)
- Range reviewed: `origin/main...2f5d4c40e`, plus the review-fix commit

## CI Status
| Check | Status |
|---|---|
| Frontend Build (TypeScript + Vite) | pass (on 2f5d4c40e / a5bc42dda) |
| Documentation Build (Docusaurus) | pass |
| API Types (OpenAPI -> TypeScript) | pass |
| Backend Tests (Python) | skipped (no Python changed) |
| PR conventions (linked issue) | pass |
| Trusted author | pass |
| CodeQL | pass |

CI re-runs on the review-fix commit.

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data in a served path: clean (navigation labels and links only, with no numbers).
- Personal data / privacy: clean. Nothing about the user is stored or logged; the place travels only in the URL, as before.
- Nonprofit and neutral: clean (no wording about legislation, candidates, faith or giving).
- Content safety: not applicable (no third-party content surfaced).
- Destructive or bulky data changes: clean.

## Strengths
- Matches item A exactly: the four labels, their order, and a sign-in-only account button. Item E: Explore is now a
  top link, and Newsletters, Your alerts and Chat & Contact are in the footer. Item B: the pills on topic drill-down
  pages still open `/stories/:id`.
- The same `NavKey` (`explore`) lights Maps / Explore in both bars. The brand gets `aria-current="page"` on `/`, so a
  hidden phone bar no longer reports a current "Home".
- Signed-in readers keep My Profile, Settings, Your alerts, Past newsletters, Newsletter and alerts, the admin links
  and Sign out.
- The governed docs (`top-navigation-decision.md`, `site-look-and-navigation.md`, `guides/site-navigation.md`) are updated
  in the same PR. The earlier decisions are kept as a record.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
1. **Story sound can't be reached when signed out.** In `web_app/src/components/SiteHeader.tsx` the PR removed
   `soundItem`, the "Story sound: On/Off" switch in the account dropdown (#1017). `Settings.tsx:275` still renders
   `StorySoundSetting` for guests, but no visible header or footer link opens `/settings` when signed out. The guest
   dropdown lists providers only, and `AlertsPage.tsx` shows its Settings link only to signed-in readers. Sound is
   off by default (`readSoundSetting()`), so a guest can no longer turn it on. Verified by reading the code paths.
   Item A requires a sign-in-only account button, so the switch belongs on the story page instead. That is a UX-lane
   design choice and is logged as **#5158** (action-item, CORE-4.2, Jira SCRUM-3010), not fixed here.
2. **The footer carried a different place from the header. Fixed in this review.** `SiteFooter.tsx` built its query
   from `headerPlace(new URLSearchParams(search), null)`, which reads the raw query only. The header uses
   `carriedPlace(pathname, queryFormLocation(...).search)`. On a story path URL (`/stories/guns/alabama`) the header
   carried `?state=AL` but the footer carried nothing. Newsletters ignored the saved town that the header's old "Past
   newsletters" item used (`newsletterArchiveHref(placeState)`), so a guest with a saved town reached the archive's
   "pick a town" screen. This works against the scope-label rule ("filters carry across navigation"). The fix uses the
   same `carriedPlace` / `queryFormLocation` as the header, plus
   `newsletterArchiveHref(headerPlaceState(pathname, query, savedLocation, null))`. New tests in
   `SiteFooter.test.tsx` cover the story path URL, the unscoped Maps / Explore link and `#impact` after the query. The
   story path test fails on the old code. `guides/site-navigation.md` now names the Maps / Explore exception, since
   the Data Explorer sets its geography in its path.

### 🔵 Nits / suggestions (Minor)
- **One destination, two names.** The header and phone bar say "Topics / Stories" and "Maps / Explore". The footer
  (`footerLinks.ts` `EXPLORE_LINKS`) and the pages still say "Data stories" (`DataStories.tsx`, `DataStory.tsx` "← Data
  stories", `routeMeta.ts`) and "Explore community data" (`PLAIN_NAMES.explore`). The owner approved the new labels
  for the top bar. Lining up the footer and page headings is the next UX round's call (#4588 named "Data stories").
- **"Documentation ↗" left the signed-in menu.** This follows item A ("signed-in account controls only"). The docs
  site is now linked only from the footer's legal links and `/developers`.
- **Weaker e2e step.** `e2e/home-link.check.mjs` now runs `page.goto('/search?state=AL&city=Tuscaloosa')` instead of
  clicking the header Search link, so "Search opens its page and keeps the place" can't fail. The unit test in
  `SiteHeader.test.tsx` still checks the Search href carries the place. On desktop the step could click the link again.
- **`SiteHeader.profileMenu.test.ts` checks the source text only** (for example `not.toContain("navigate('/chat')")`).
  A render test of the signed-in menu would be stronger.
- **Stale comments** in `Settings.tsx` and `DataStory.tsx` still mention "the site menu" for sound (folded into #5158).

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Branch `feat/5143-…`; `Closes #5143`; the issue has all four parts and the Attributes table (CORE / CORE-4.2) |
| Conventional Commits | Yes | `feat(nav): …`; the review fix is `fix(nav): …` |
| No fabricated data | Yes | Scan clean |
| New Python in `packages/` | n/a | No Python |
| dbt for transformations | n/a | |
| Naming | n/a | |
| Keys | n/a | |
| Calendar years | n/a | |
| Scope label matches filter | Yes, after the fix | The footer now carries the header's place; Maps / Explore is unscoped by design and documented |
| Match evidence on filtered tiles | n/a | |
| Docs | Yes | Three governed pages updated; no new root `.md` |
| Telemetry and logging | n/a | |
| Tests | Yes | navActive, homeTopic, SiteHeader, profileMenu and SiteFooter tests updated or added |
| Shared libraries | n/a | |
| Owner navigation decisions (target sitemap A–G) | Yes | A, B and E applied; C, D, F and G untouched; it doesn't contradict `top-navigation-decision.md`, which records the new decision |

## Test Coverage
Run locally in the PR worktree by the reviewer:
- `npx tsc --noEmit`: pass (before and after the fix).
- `npx eslint` on all touched files: pass.
- `npx vitest run` (whole suite): 4,032 of 4,033 pass. The one failure is a 5 s import timeout in `SiteHeader.test.tsx`
  "brand logo", under full-suite load only; the file passes on its own (37 of 37 in the targeted run). After the fix,
  `SiteFooter.test.tsx` and `footerLinks.test.ts` pass (9 of 9).
- `node e2e/home-link.check.mjs` against a dev server from this worktree: every 360px check passes on a warm server.
  The script then times out at the `/search` box. The same timeout happens on main (2664abdea), so it predates this
  PR and is logged as **#5159**.
- A separate Playwright check at 320, 360, 390, 412, 1024 and 1440px found no sideways scroll. The header row is 48px.
  All four phone-bar labels fit at 320px (the widest label is 72px in an 80px tab). Desktop shows exactly the four
  links. The brand has `aria-current="page"` on `/`. The footer links carry `?state=AL&city=Tuscaloosa`.

## Verdict
**approve-with-nits.** Nothing is blocking. The footer's place-carrying gap is fixed on the branch. Story sound for
signed-out readers (#5158) and the pre-existing e2e timeout (#5159) are follow-ups. Merge once the required checks pass
on the review-fix commit.
