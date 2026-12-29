---
pr: 5390
branch: feat/5385-one-page-home
title: "feat(web_app): one-page Home without the map, National as Data Stories, and explorer map fixes"
author: jcbowyer
reviewed_at: 2026-12-25
reviewer: coordinator (independent agent review)
head_sha: e8510ded7e8b85c4ef951e9555c1c76c56c7ecc2
verdict: approve-with-nits
---

# PR Review: feat(web_app): one-page Home without the map, National as Data Stories, and explorer map fixes

## Summary

Home becomes one page (town, National tiles, How it works, Search), the header follows it, the weekly email becomes one
Subscribe button, and a state's meeting map shades counties by share. The Subscribe flow and the county share rules hold
up when traced, and the 7 test failures seen at `92e6b2548` are fixed in `e8510ded7`. Nothing is blocking. Three
behaviour problems are worth fixing: county readers get an always-empty home search, a repeat search from the hero
doesn't move, and the header's town link can lead to a different town than it names.

## Scope of Change

- Files changed: 57 (+2537 / -870, `web_app/src/lib/api.types.ts` +39 included)
- Areas touched: api / web_app / web_docs
- Commits:
  - `6f7d7c1eb` feat(api): count topic questions for the Data Maps Explorer tile
  - `d8f70f1e3` feat(web_app): one-page Home without the map, National as Data Stories tiles
  - `e62044732` docs(web_docs): record the one-page Home and add after pictures
  - `0e33d707c` feat(web_app): search-first top of Home and a Subscribe button in Your Town
  - `e8510ded7` fix(web_app): keep the neutrality line in Home's own source and update tests
  - plus bot review commits
- Range reviewed: `a2318b0f6..e8510ded7`. The branch is behind `main` (#5388, #5389, #5391).

## CI Status

On the branch head with `e8510ded7` (run 51896176622):

| Check | Status |
|---|---|
| Frontend Build | pass |
| Backend Tests | pass |
| API Types | pass |
| Documentation Build | pass |
| PR conventions | pass |

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: clean.
- Fabricated data: clean. Counts come from the API or static manifest; missing data falls back to words.
- Personal data: clean. No address is asked for before the tap; nothing new is logged.
- Destructive data changes: clean.
- Neutrality and trends: no loaded words or sides found; the neutral line is still on Home (`HomeV9.tsx`, drawn in `HomeAbout`). County
  shares use `areaShare` (20 recorded and 3 topic meetings), not raw counts.

## Strengths

- "You're subscribed" is drawn only from the server's `notify` / `weekly_email`; a failure says the reader is not
  subscribed. A follow with email off gets the `PUT /follows/notify` it needs.
- County shading reuses the existing share floor and roll-up.
- `GET /api/topics/question-counts` reads the same table as the panel and has a test.

## Findings

### 🔴 Blocking (Critical)

None. The earlier Frontend Build failure (stale source-reading tests that `vitest --changed` never picked up) is fixed;
the #672 rule (Data explorer not in the main menu) is still tested.

### 🟡 Should fix (Important, non-blocking)

1. **County readers' home search always comes back empty.** `HomeV9.tsx` passes `city: town.name` to `SearchSection`,
   and `homeTown` uses the county name for a reader outside any city (`HomeHero.tsx`). The search API has no city by
   that name: locally, `?q=budget&state=AL&city=Tuscaloosa County&types=meetings,decisions` returned 0, while
   `city=Tuscaloosa` returned 246. Fix: for a county, hold by county (`county_fips`) or search the state and say so.
2. **A second search from the hero does nothing visible.** With `#search` already in the address, submitting the hero box
   or tapping another "Try" chip calls `navigate` with no `searchJump` (`HomeHero.tsx`); `useJumpToSearch` sees the same
   hash and doesn't scroll, and `ScrollToTop` returns on a hash. Results change off screen. Fix: pass
   `state: { searchJump: Date.now() }`. Traced in code, not run in a browser.
3. **Header names one town and links to another.** On a town page for a place other than the saved one, the header shows
   `pagePlace`, but the link is `/${carried}#town` and `carried` doesn't include `pagePlace` (`SiteHeader.tsx`
   `sectionHref`). The reader lands on the saved town. On `main` this control opened the picker. Fix: put the named
   place in the link, or link a page place to its own page.
4. **"Every Monday" is promised, but nothing is scheduled.** `weekly-edition.yml` has no cron. The new confirm and
   success copy says "one email a week, on Mondays" ("You're subscribed…"). The PR body says so; hold the wording or add
   the schedule before production. For a place with no editions the heading promises notices "when new local meetings
   … are published", which disagrees with the weekly-on-Mondays confirm text.
5. **Shelter tile may not match the shelter map after merging `main`.** The tile reads `/shelter-states`, which counts
   with SQL only; #5391 (on `main`) made `/shelter-points` also drop private shelters at read time. Until the rebuild
   agrees, the two can differ (#5103). This starts on `main`; log an issue if not fixed here.
6. **Wrong status line on the county "came up" view.** `MeetingTopicView.tsx` now adds every county with recorded
   meetings to `shares`, but the status still says "N counties with meetings read". Say "with recorded meetings" for
   `came_up`.

### 🔵 Nits / suggestions (Minor)

- `NewsletterSignup.tsx` `SignedIn`: `asking` is never reset after success, so turning the email off shows the confirm
  box (with autofocus) instead of the Subscribe button.
- Signed-in readers on town, edition and record pages can turn the email off there, but no longer unfollow there.
- The header's National item no longer switches another page to national scope. Not listed under "Removed from main".
- Dead after this PR: `HomeDataStories`, `utils/heroPrefetch.ts`, `scrollToStoryForTopic`, the `homeTopics` prop of
  `SiteHeader`, and the `?story=` that `storyCloseHref` still carries to Home.
- `utils/topicThings.ts` says its tiles are on `/stories`; they are on Home's National section.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | yes | `Closes #5385`, four parts, CORE-4.2 |
| Conventional Commits | yes | |
| No fabricated data | yes | |
| New Python in `packages/` | yes | route only |
| Scope label matches filter | partly | labels match the filter; county search (Should fix 1) and header link (3) |
| Nonprofit and neutral | yes | |
| Trends are shares | yes | |
| Docs | yes | three pages updated |
| Telemetry and logging | partly | `question-counts` has no span of its own |
| Tests | partly | no test for the county shading in `MeetingTopicView` |

## Test Coverage

New tests cover the question counts route, the search section, section reach, topic things and the signup views. Not
covered: county shading in the explorer, the county reader's search, a repeat hero search. No suites or builds were run
locally; CI results are above. One read-only query pair was sent to the local API for Should fix 1.

## Verdict

**approve-with-nits**: nothing blocks. Should fix 1 to 3 are small and worth fixing before or right after merge; 4 to 6
can follow. The branch is behind `main`.
