---
pr: 5120
branch: fix/5117-stories-place-and-topic-bar
title: "fix(stories): remove duplicate place controls and broken topic-bar clutter (#5117)"
author: jcbowyer
reviewed_at: 2026-12-23
reviewer: coordinator (Claude Opus 5.5, independent reviewer of an Antigravity-built PR)
head_sha: ecd0cc57caa823fc0c4f4f2b6901ae79c0877ac2
verdict: approve-with-nits
---

# PR Review: fix(stories): remove duplicate place controls and broken topic-bar clutter (#5117)

## Summary

On Data Stories (`/stories`) the PR removes the page's own **Choose your town** button (`PlaceControl`) and its
**National** button, which repeated the header's `Town ▾ | National` control on the same screen. A city view keeps one
line with **All of [state]** to step out to the state. It also drops the unexplained `+` after every topic pill in the
header strip, and hides that strip on phones on Data Stories, as phone Home already does. The page itself lists every
topic as a card there. I traced the header control. `/stories` is in `SCOPED_ROUTE_PREFIXES`, so the header's National
side clears `?state=&city=`, its town side writes the saved town back (`searchForScope`), and its picker writes the picked
place into the address and remounts the page (`usePlacePick`). Every place change the removed buttons offered is still
one or two taps away in the header, so readers lose nothing they need. The change is small, has tests that fail without
it, and keeps the owner's navigation decisions. Verdict: approve-with-nits.

## Scope of Change

- Files changed: 5 (+82 / -29, not counting this review file)
- Areas touched: web_app, web_docs
- Commits:
  - 3c75022fa fix(stories): remove duplicate place controls and broken topic-bar clutter
  - ecd0cc57c docs(pr-5120): auto-write rubric review [skip review] (bot; replaced by this file)
- Range reviewed: `93d9bf034..ecd0cc57c`

## CI Status

| Check | Status |
|---|---|
| Frontend Build (TypeScript + Vite) | pending at review time |
| Documentation Build (Docusaurus) | pending at review time |
| API Types (OpenAPI -> TypeScript) | pending at review time |
| Backend Tests (Python) | skipped (no Python changes) |
| PR conventions (linked issue) | pending at review time |
| Trusted author | pass |

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: clean.
- Fabricated data in a served path: clean. No numbers were added. The test mocks stay inside the test file.
- Personal data / privacy: clean. Nothing new is stored or logged.
- Nonprofit and neutral: clean. No wording about legislation, candidates, places of worship or giving.
- Destructive or bulky data changes: clean.

## Strengths

- Each place change now has one home, the shared header control. That is the problem both judges flagged in
  navigation round 1.
- The city → state step stays on the page, as `web_app/CLAUDE.md` asks, and state and national views drop a bar that
  only repeated the heading.
- The phone rule reuses the existing `#4138` selector (`body:has(#data-stories, .stories-hub)`) instead of adding a
  second mechanism.
- The tests render the real page and header. The 5 new tests fail on `main`'s `DataStories.tsx` and
  `SiteHeader.tsx` (checked: 5 of 12 failed with the old files swapped in) and pass with the change.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

None.

### 🔵 Nits / suggestions (Minor)

1. `web_app/src/pages/DataStories.tsx:100`: the #4562 behaviour is gone. On `/stories` scoped to a town other than
   the reader's saved one, the page button named the saved town ("Kingsport, TN") and switched to it in one click.
   The header's town side now names the page's town, and after a trip to National its `back` state returns to the
   town the page had, not the saved one. Getting back to your own town now takes the picker. That is acceptable for
   this issue, which asked for the button to go. If readers miss it, the header could offer the saved town when it
   differs from the page's town. Checked by reading `HeaderPlaceScope.tsx`, `headerPlace.ts`
   (`phonePlaceState`, `searchForScope`) and `PlaceControl.tsx`.
2. `web_app/src/components/stance/PlaceControl.tsx` is still used elsewhere (story screens), so it is rightly kept.
   `storyPlaceDisplay` is no longer imported by `DataStories.tsx`, but it is still exported and used, so nothing is
   dead.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Branch `fix/5117-…`; `Closes #5117`; the issue has Problem, Done when, Contract, Read first, and story CORE-4.2 with a Jira link |
| Conventional Commits | Yes | `fix(stories): …` |
| No fabricated data | Yes | Scan clean |
| New Python in `packages/` | n/a | No Python |
| dbt for transformations | n/a | |
| Naming | n/a | |
| Keys | n/a | |
| Calendar years | n/a | |
| Scope label matches filter | Yes | The heading still names the URL's place; the header names the same scope (`headerPlaceState` → `scoped`/`national*`); All of [state] moves the URL and the label together |
| Match evidence on filtered tiles | n/a | |
| Docs | Yes | `web_docs/docs/guides/data-stories.md` updated in the same PR |
| Telemetry and logging | n/a | |
| Tests | Yes | New `DataStories.test.tsx` and `SiteHeader.test.tsx` cases fail before the change and pass after it |
| Shared libraries | n/a | |
| Owner's navigation decisions (target sitemap A–G, top-navigation-decision.md) | Yes | Header items unchanged (A); pills on `/stories` still link to `/stories/:id` (B, G); no home, town-page or account-menu change (C, D, E); no colour change (F) |

## Test Coverage

Run locally in the PR's worktree (`~/projects/on-5117`, head `ecd0cc57c`):

- `npx tsc --noEmit`: pass.
- `npx eslint` on the 4 changed source and test files: pass.
- `npx vitest run` on `DataStories.test.tsx`, `SiteHeader.test.tsx`, `SiteHeader.profileMenu.test.ts`,
  `SiteHeader.revealSelected.test.ts`, `HeaderPlaceScope.test.tsx`, `stance/PlaceControl.test.tsx`: 38 of 38 passed.
- Failing-first check: with `main`'s `DataStories.tsx` and `SiteHeader.tsx` put back, 5 of the 12 tests in the two
  changed test files fail. Files restored afterwards.
- The e2e `story-flow.check.mjs` reads `stance-scope` only on a story page (`/stories/:id`), which this PR doesn't
  touch.
- Not run here: a browser check at 390×844. The PR body says it was checked in headless Chromium.

## Verdict

**approve-with-nits.** Nothing has to change before merge. Nit 1 is a possible follow-up if readers ask for the
saved-town shortcut back.
