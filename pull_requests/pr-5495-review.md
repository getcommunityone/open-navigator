---
pr: 5495
branch: feat/5492-home-quotes-row
title: "feat(home): a What people say at meetings row of quotes under the headline (#5492)"
author: jcbowyer
reviewed_at: 2026-12-28
reviewer: an independent read-only reviewer (Claude Sonnet) against the rubric, then the author's own read (Claude Fable 5.2) after its findings were fixed; the automated scan ran first
verdict: approve-with-nits
---

# PR Review: feat(home): a What people say at meetings row of quotes under the headline (#5492)

## Summary
After their update on 28 December 2026, all three prototypes show a row of quotes from public meetings under Home's
headline. Home showed no words anyone said at a meeting. Now it has a row, "What people say at meetings", under the band
and before the clips, at every width: up to six cards, each with the topic, the side the speaker took in the question's
own words, the quote, "A public speaker", the place, the date and a link that opens our meeting page at that second. A
new route, `GET /api/meeting-quotes/home`, picks them: for each topic, one speaker for and one against.

The independent reviewer found two blocking privacy problems in the first draft. Both were fixed before the branch was
pushed, so no commit on this branch carries them.

## Scope of Change
- `api/routes/meeting_quotes.py` (new): `HOME_SQL`, `HomeQuote`, `servable`, `balanced`, the route. Registered in
  `api/main.py` and `api/app.py`; cached by its exact path in `api/main.py`.
- `api/content_safety.py`: `_SPEECH_TERMS`, `is_unsafe_speech`, `safe_speech_sql` (a longer word list for spoken quotes;
  the listing list and its callers are unchanged).
- `web_app/src/api/meetingQuotes.ts`, `web_app/src/components/home/HomeQuotes.tsx` (new), `web_app/src/pages/HomeV9.tsx`,
  `web_app/src/lib/api.types.ts` (regenerated).
- Tests: `tests/test_api_meeting_quotes_5492.py`, `HomeQuotes.test.tsx`, `meetingQuotes.test.ts`,
  `HomeV9.sectionOrder.test.ts`.
- Docs: `top-navigation-decision.md`, `guides/site-navigation.md`, `rate-limits.md`. Pictures:
  `pull_requests/assets/5495/`.

## CI Status
See the PR checks on the head commit. Frontend Build, Documentation Build, Backend Tests and API Types must be green.

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: none.
- Fabricated data: none. Every quote, label, place and date comes from served tables. With no quotes, a missing table or
  a failed read, nothing is drawn. The test values are in the test files only.
- Personal data: the speaker is never named, and the answer carries no name or speaker label. Only `quote_served` is
  read, and only a public speaker's quote that passed the resident allowlist with nothing cut. dbt drops turns flagged
  for a possible minor or student, an illness or a personal case before serving. School districts are left out.
- Neutrality: each topic shows one speaker for and one against on the same question; a question with one side is not
  shown; the newer quote leads, never a side; both sides get the same plain chip; the side labels are the question's own
  (`topic_question`), the ones the topic pages use. The row's own words are plain: "What people say at meetings", "A
  public speaker", "Hear it at".
- Content safety: a new feed of third-party text, so the filter has tests: unsafe and strong words are left out in the
  query and again in Python, and a dropped quote takes its pair with it.
- Our numbers match: the row shows no count.
- Tiles open our own pages: the link is `meetingPageHref` to `/meetings/video/:id?t=`, same tab.
- Destructive changes: none. The route is read-only.

## Findings

### 🔴 Blocking (found by the independent reviewer in the first draft, both fixed before the push)
1. **A resident's name could have reached Home.** The first draft took officials' quotes too
   (`quote_name_filter IN ('official', 'kept')`). In `meeting_reading_side.sql` the 'official' filter keeps officials'
   names and a resident's name shortened to "First L.", and heard first names pass. No served column says which official
   quotes hold none. Fixed: public speakers only, filter 'kept'. A second check in Python (`servable`) drops any other
   speaker group and its pair. A read-only count on the local warehouse found no official quote with a "First L."
   pattern today, but the rule did not guarantee it.
2. **"No one is named" was not true.** A quote may hold the name of a place or a body. Fixed: the row says "Speakers
   aren't named", and a test refuses the old words.

### 🟠 Should fix (all fixed in this PR, or logged)
1. **A card with no link.** A Facebook copy would have passed the query, and its page can't open at a second. Fixed: the
   query takes an 11-character YouTube id only.
2. **"An official" rested on the read's role label**, which the roster doesn't have to confirm. Gone with finding 1.
3. **"For" always led the row.** Fixed: inside a pair the newer quote comes first; a test checks the order never looks at
   the side.
4. **A reader couldn't check the balance**: cards showed neither side nor question. Fixed: each card carries the
   question's own label for its side. A question without both labels is not shown.
5. **No way to remove a quote.** Hide and remove requests cover comments and passages, not quotes from the meeting read,
   here or on the topic pages. Logged: #5493.
6. **The safety word list was narrow** for raw speech. Fixed here with a longer list for spoken quotes; the listing feeds
   still use the short list. Logged: #5494.

### 🟡 Nits
- No test runs the query; the tests read its text. It was run by hand against the local warehouse (6 rows, three pairs,
  99 ms).
- The test of the request called its own mock. Fixed: `meetingQuotes.test.ts` checks the URL against the HTTP client.
- An empty answer (no quotes, or a table not yet published) is a 200 and is cached like any other until the data
  version changes or the cache time runs out. A publish changes the data version.
- The waiting box has a fixed height (432 px on a phone, 400 px wide); with no quotes it collapses and the page moves
  once.
- On a phone the note under the cards wraps to three lines.
- A recording could be in both date tables for a moment during a refresh; the query then uses `event_meeting`.
- The local API keeps answers on disk across restarts, so a restart served the first draft's answer until the on-disk
  cache was switched off for the check (`API_RESPONSE_CACHE_SHARED_DIR=`). A new container starts empty.

## Follow-ups logged
- #5493: hide and remove requests don't cover quotes from the meeting read.
- #5494: the listing safety word list has no slurs, threats or strong language.

## Checks run
- `pytest` on `tests/test_api_meeting_quotes_5492.py`, `test_response_cache_allowlist_3540.py`,
  `test_api_reels_5432.py`, `test_api_search_help_events_5252.py`, `test_api_app_meeting_routes.py`: 94 passed.
  `ruff check` and `ruff format --check` on the three Python files: passed.
- `npx vitest run` on 12 test files (5 for the changed code, 7 that scan the whole source tree): 107 passed, 0 failed.
- `npx tsc -p` on the changed files: 0 errors. `npx eslint` on the changed files: 0 problems. `npm run gen:api` rerun
  after the last route change.
- Browser, local copy of this branch against the local API: at 390 by 844 the row is 449 pixels tall with 6 cards,
  every "Hear it" link is 44 pixels tall and the page doesn't scroll sideways. At 1440 by 900 four cards are in view
  and the row is 417 pixels tall. A final pick's link, `/meetings/video/tyx9MKKhpiE?t=4426`, opened that meeting's own
  page (`/meetings/75882?t=4426`, Bella Vista City Council) at "the cited moment 1:13:46", and the transcript there
  holds the quote's words, said by a "Public speaker".
- Not checked: a real phone; each of the six links one by one; the e2e browser journeys.

## Verdict
approve-with-nits
