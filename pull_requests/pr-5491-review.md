---
pr: 5491
branch: feat/5489-home-weekly-sample-link
title: "feat(home): a See a sample link beside the weekly email button, opening a real edition (#5489)"
author: jcbowyer
reviewed_at: 2026-12-28
reviewer: an independent read-only reviewer (Claude Sonnet) against the rubric, then the author's own read (Claude Fable 5.2) after its findings were fixed; the automated scan ran first
verdict: approve-with-nits
---

# PR Review: feat(home): a See a sample link beside the weekly email button, opening a real edition (#5489)

## Summary
All three prototypes show a "See a sample" link beside the weekly email button, so a visitor can see the email before
giving a town. Home had none. Now, with no town chosen, the band shows "See a sample: Tuscaloosa, Alabama" (the name
comes from the answer) beside "Get your town's weekly email". It opens that place's edition page on our own site, in the
same tab. A new route, `GET /api/editions/sample`, names the edition.

## Scope of Change
- `api/routes/editions.py`: `SAMPLE_SQL`, `EditionSampleResponse`, `GET /api/editions/sample` (before the
  `/{jurisdiction_id}/{week_start}` route, so "sample" is never read as a place id).
- `web_app/src/api/editions.ts`: `fetchEditionSample`. `web_app/src/lib/api.types.ts`: regenerated.
- `web_app/src/components/home/HomeHero.tsx`: `weeklySample`, `sampleQuery`, the link, the room held while it loads, the
  reworded note.
- Tests: `tests/test_api_editions.py`, `web_app/src/components/home/HomeHero.test.tsx`.
- Docs: `weekly-edition-design.md`, `top-navigation-decision.md`, `rate-limits.md`, `guides/site-navigation.md`.
  Pictures: `pull_requests/assets/5491/`.

## CI Status
See the PR checks on the head commit. Frontend Build, Documentation Build, Backend Tests and API Types must be green.

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: none.
- Fabricated data: none. The place, its name and the week come from `weekly_edition`. With no edition, a missing table
  or a failed read, no link is drawn. The test values are in the test files only.
- Our numbers match: the route serves no counts. The edition page counts late meetings too, so a count on Home could
  have disagreed with it; the first draft served two and the reviewer caught it.
- Scope label: the link names the place it opens.
- Tiles open our own pages: the link opens `/this-week/:jurisdictionId/:weekStart`, in the same tab. That page has
  breadcrumbs (state, county, town).
- Personal data: none. The route serves a government's id and name and two dates.
- Neutrality: "See a sample" and a place name. The pick is by a fixed rule on counts (most decisions, then newest), not
  on what was decided. The edition page already shows the nonprofit line.
- Content safety: no new feed. The edition page is the one already served.
- Destructive changes: none. The route is read-only.

## Findings

### 🔴 Blocking (Critical)
None.

### 🟠 Should fix (found by the independent reviewer, all fixed in this PR)
1. **The answer carried counts the page could contradict.** `decision_count` and `meeting_count` came from the table,
   and the edition page reconciles late meetings. Fixed: the route serves no counts, and a test checks the query selects
   none. The contract change is a dated note on #5489.
2. **A school district could be the sample.** A district's edition is a "place" edition as well, and the link sits beside
   "Get your town's weekly email". Fixed: the query joins `jurisdictions` and keeps cities and towns; a test checks it.
3. **The link appeared a moment after the button** and moved the note. Fixed: its room is held while the answer loads
   (`home-weekly-sample-wait`), and a test covers the wait, the answer, no answer and a failed load.
4. **The note read as being about the sample** ("Choose your town first" right under the link). Fixed: "To get the
   email, choose your town first. One a week, on Mondays."

Also taken from its nits:
- The failed-read path (500) had no test. Added.
- `sampleQuery` is exported and tested: the request is made only when no town is chosen.
- The module docstring said every route takes a place id. Corrected.

### 🟡 Nits
- On a phone the band is 67 pixels taller (333 before, 400 now): the link takes its own row and the longer note wraps
  to two lines. A shorter note that fits one line would give back about 19 pixels.
- `ruff format --check` would reformat lines of `api/routes/editions.py` that this PR didn't write. Left alone;
  `ruff check` passes.
- The sample today has one decision. Recent editions hold few (3 of 6,650 city and town editions in the four newest
  weeks hold any), so the pick will improve as more meetings are read.

## Follow-up logged
- #5490: three editions are marked quiet (no meeting recorded) and still list decisions (Port Jervis and New Paltz, New
  York, week of 14 December: 5 and 3 decisions, 0 meetings). The sample rule leaves quiet editions out, which is why the
  two editions with the most decisions are not the pick.

## Checks run
- `pytest tests/test_api_editions.py tests/test_response_cache_allowlist_3540.py`: 57 passed. `ruff check` on the two
  Python files: passed.
- `npx vitest run` on 12 test files (5 for the changed code, 7 that scan the whole source tree): 96 passed, 0 failed.
- `npx tsc -p` on the changed files: 0 errors. `npx eslint` on the changed files: 0 problems. `npm run gen:api` rerun
  after the last route change.
- The local API on this branch answers `GET /api/editions/sample` with Tuscaloosa, Alabama, 2026-12-07 to 2026-12-13.
  A read-only query of the local warehouse by hand gives the same row.
- Browser, local copy of this branch against that API: at 390 by 844 with no town, the button is 46 pixels tall, the link
  is on its own row at 226 by 44 pixels, and the page doesn't scroll sideways. The link opened
  `/this-week/tuscaloosa_0177256/2026-12-07` ("Our Town Weekly · Tuscaloosa, Alabama", 7–13 December 2026). At 1440 by
  900 the link sits beside the button.
- Not checked: a real phone; the wait state in a browser (a test covers it); the e2e browser journeys.

## Verdict
approve-with-nits
