---
pr: 4592
branch: fix/4565-lists-home-release-review
title: "fix(web_app): list pages and home say what they show (release review lists-home) (#4565)"
author: jcbowyer
reviewed_at: 2026-12-18
reviewer: claude-opus-5-5 (/pr-review)
head_sha: bfcfb3c690b2eacfb36b6bade82559256d072915
verdict: approve-with-nits
---

# PR Review: list pages and home say what they show (#4565)

## Summary

Closes #4565 (release review v1.0.0-rc.1, 2026-12-18, lists-home cluster). The list pages (Events, People, Near home,
Who governs, Nonprofits), the home hero subtitle, search start and the Money and talk links now say what they show and
promise only what the pages do. A dbt test checks that non-meeting recordings stay out of the recent transcribed
meetings. The independent review found nothing blocking.

Repairs in this pass:

- **Merge conflict with main (merge gate).** The PR was `CONFLICTING`, so GitHub never started the required
  pull_request checks, and the Trusted author check ran an old copy of `author_trust.py` from before #4591. I merged
  `origin/main` into the branch (a merge, not a rewrite). In `web_app/src/pages/town/YourTown.tsx` I kept main's `?tab=`
  support (#4561) and its find box, plus this branch's `ask` title (#4565). `YourTown.test.tsx` keeps both sides' test
  blocks under one set of mocks.
- **Who governs loading label (nit, fixed).** The loading state now records which lookup is running. "Looking up…"
  shows only on the button the reader pressed: "Use my location" for a location lookup, "Look up" for a ZIP.

## Checks

- `tsc --noEmit -p .` in web_app: exit 0, run after the Who governs fix and again after the merge.
- vitest, 21 files: the 8 test files this PR changes, the test files that import or read the changed modules, and every
  test in `src/pages/town`. 189 passed, 0 failed (`--reporter=json`).
- `WhoGovernsPage.test.tsx` alone, after the label fix: 8 passed, 0 failed.
- CI on the merged head: every required check passes (Frontend Build, Documentation Build, Backend Tests, API Types),
  as do PR conventions, Trusted author, CodeQL and the auto-review writer. The PR is mergeable.
- The independent review's own runs at 439a3a8dc: vitest 151/151; tsc clean; `python -m models.odcs --check` found 207
  contracts current; dbt compile of `assert_recent_transcribed_meeting_excludes_not_a_meeting` passed. A read-only run of
  that test returned 43 rows (39 + 4), which matches the PR's pre-rebuild count. A precision probe of the new
  event_title rule found only non-meetings (assemblies, parades, ceremonies).

## Rules

- **Neutrality and plain words (#4310, #4493):** no loaded words were added. "Budget Watch", "rhetoric" and "only
  talked about" were removed, and a test guards against them. No verdict for a whole place.
- **No fabricated data:** People shows "on this page" when the uncapped count is missing, never a made-up total. The
  every-place line names states from the events API's real `state_code`. The doc's figures are dated 2026-12-18.
- **Privacy:** no addresses or names are touched. Who governs still asks for no street address, and its test still
  checks that.
- **Docs:** the PR updates `data-center-meeting-lean.md`, `governing-bodies.md`, `local-events.md`,
  `whats-new-recent-meetings.md` and `your-town-pages.md` under `web_docs/docs/development/`. No
  doc covers the /people count line or the "Choose your place" button yet (nit 4).

## Nits

1. `web_app/src/components/home/HomeHero.tsx:62`: the subtitle is about one line longer on a phone. Nobody has measured
   the owner's rule that the map's top edge stays above 45% of a phone viewport. Check at 390x844.
2. `web_app/src/pages/Events.tsx:72-90`: a reader with a saved place on `?scope=all` gets no link back to their own
   place. Consider "See events in <saved place>", linking to /events.
3. `web_app/src/pages/PeopleFinder.tsx:79-82` (`officialsSummary`): the range starts from the page number but ends at
   `people.length`. Rows with no id are dropped, so page 1 can read "1–97". Past the last page it reads "Showing 0 of
   the 0 officials on this page". Both are edge cases.
4. No governed doc describes the /people count line or the "Choose your place" button. `site-map.md:285` still
   describes /people only briefly.
5. `data-center-meeting-lean.md` says the 3,607 event_title rows are "almost all school assemblies, graduations, awards
   and ceremonies". Only 35 titles were reviewed by hand, but two random samples of 40 support the claim. Wording only.
