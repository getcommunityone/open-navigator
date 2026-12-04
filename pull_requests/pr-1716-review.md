---
pr: 1716
branch: fix/1705-one-number-per-count
title: "fix(stories): one number per count on the data center story's screens"
author: jcbowyer
reviewed_at: 2026-12-03
reviewer: read-only subagent (Sonnet) and coordinator (Claude Fable 5.2)
verdict: approve-with-nits
---

# PR Review: fix(stories): one number per count on the data center story's screens

## Summary

The PR fixes five of the seven cases in #1705 where one count showed different numbers on different screens: the
Overview map's meeting total, "meetings read", the passage list's cap, two kinds of "recorded votes", the site counts
on Sites and Over time, and a wrong lead number while loading. It works: each sentence was read off the page against
the live API. The review found two Important faults in the site timeline, both fixed on the branch: using the served
status in one year only made a site step backwards for that year, and the strip and the map counted a site with no
status by different rules. The two remaining cases need the API and stay on #1705.

## Scope of Change

- Files changed: 22 (+231 / -44 before the review fixes), plus this review file
- Areas touched: web_app, web_docs
- Commits:
  - a62e51f8 fix(stories): one number per count on the data center story's screens
  - a follow-up commit with the review fixes below
- Range reviewed: merge base with `main`..a62e51f8

## CI Status

| Check | Status |
|---|---|
| Frontend Build (TypeScript + Vite) | re-runs on the head commit |
| Documentation Build (Docusaurus) | re-runs on the head commit |
| Backend Tests (Python) | re-runs on the head commit |
| API Types (OpenAPI -> TypeScript) | re-runs on the head commit |
| PR conventions (linked issue) | pass |

Local, on the head commit: `npx vitest run` 139 files and 1,207 tests pass; `npx tsc --noEmit` clean; `npx eslint` on
the changed files 0 errors. The `e2e/` checks were not run (they need the local API).

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: clean.
- Fabricated data in a served path: clean. Every number printed is served, or is the difference of two served numbers
  (the meetings not placed in a state), shown only when above 0 and only when the state rows are present. No sentence
  states a zero. Test figures mirror the issue's numbers and are labelled as test data.
- Personal data, privacy and data ethics: clean.
- Destructive or bulky data changes: clean.

## Strengths

- Each fix sits where the number is made (`mapMeetingTotals`, `cappedLead`, `phaseInYear`, `storyStats`) and degrades
  to the old wording when a total is missing.
- The scope is right: the map's full total is passed only at national scope, and "(of M where it came up)" uses the
  same scope's own total; a broader scope's borrowed line gets none.
- Every row has a test that fails if the fix is reverted.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

1. **`web_app/src/utils/siteTimeline.ts`, `phaseInYear`. Fixed on the branch.** The served status was used only when
   the year equalled the resting year. A site dated operating but under construction today showed as operating the
   year before, under construction at rest and operating again the year after. Fix made, as a deliberate rule: up to
   today a site is never shown further along than its status today; at rest it has its status; after today it moves
   on only at a dated step that is still ahead; a cancelled or no-longer-listed site stays so. Tests cover each case
   and check that no mix of status and dates steps backwards. Checked on the live data: operating reads 59, 72, 90,
   1,096, 1,097, 1,098 from 2023 to 2028.
2. **`web_app/src/utils/screenBoxes.ts` and `siteTimeline.ts`, a site with no status. Fixed on the branch.** The strip
   counted it as "status not published" while the map and the year columns gave it its dated phase. Fix made: the
   strip takes `restingCounts()`, which uses `phaseInYear` itself, so there is one rule. An unknown status word is no
   longer cast to a phase.

### 🔵 Nits / suggestions (Minor)

1. **`chartInsight.ts`, `mapMeetingTotals`. Fixed on the branch.** With no state rows it would have said every meeting
   was "not placed in a state". It now says nothing unless state rows are present.
2. **`dataStory.ts`, the "was divided" sentence. Fixed on the branch.** It still said "recorded votes went 9 for and
   3 against" for ballots and could print a zero. It reads "the votes cast were 9 for and 3 against", with a side that
   has none left out.
3. **`stanceEvidence.ts:243` and `:252`** ("N decisions with recorded votes, X for and Y against") are about decisions
   and worded so, but can still print "0 against". Not changed here.
4. **`ChartScreenBoxes`** still prints the loaded count as "on record" when the API gives no total for a capped list,
   and the chart note ("Showing the most recent 500 of 6,323.") now repeats the new lead.
5. **Loading.** The stats row is empty until the meetings count arrives and then fills, a small layout shift on the
   Overview. If a request reports ready with no data, the row stays empty.
6. **Tests.** The component wiring (the total passed only at national scope; the capped wording in `FitDisplay`) has
   no test; the helpers do.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Branch `fix/1705-one-number-per-count`; `Refs #1705` (two API cases stay open); the issue has the four parts and a dated comment with the traced causes |
| Conventional Commits | Yes | `fix(stories): ...` with the co-author trailer |
| No fabricated data | Yes | Scan clean; no zero stated |
| Scope label matches filter | Yes | Totals are the scope's own; the national-only map total is not passed at state or city scope |
| Docs | Yes | "One number per count" in `guides/data-stories.md` |
| Tests | Yes | One or more per row, each failing on revert |
| Python, dbt, naming, keys, years, match evidence, telemetry | n/a | Frontend and docs only |

## Test Coverage

Unit tests cover the map totals, the two basis wordings, the capped lead, both vote phrases and their zero cases, the
site phase rule (every case and a no-backwards sweep), the strip's counts, and the stats row while loading, after a
failure and at zero. Checked by hand against the live API at national scope. Not covered: state and city scopes in a
browser, phone sizes, and the component wiring named above.

## Verdict

approve-with-nits. Both Important findings are fixed on the branch. Merge when the required checks are green on the
head commit. #1705 stays open for the public-against count and "51 states".
