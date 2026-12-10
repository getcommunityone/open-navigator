---
pr: 3039
branch: feat/3036-topic-map-date-window
title: "feat(map): topic maps count a period, the past three months by default (#3036)"
author: jcbowyer
reviewed_at: 2026-12-10
reviewer: read-only reviewer subagent (Claude Sonnet) and coordinator (Claude Fable 5.2)
verdict: approve-with-nits
---

# PR Review: feat(map): topic maps count a period, the past three months by default (#3036)

## Summary

The owner asked for a date filter on the topic maps that defaults to the last three months. The PR adds a
meeting-grain mart, `topic_meeting_reading`, so the unit-reading maps can count a period; a `window` parameter on
`GET /api/topics/{topic_slug}/unit-readings`; and one switch on the map (Past 3 months, Past year, All time). A dbt
test holds the new mart's sums to the all-time table count for count, and `window=all` returns the earlier numbers
exactly. The reviewer found nothing blocking and nothing that should be fixed before merge. One of its nits was a real
rough edge (an empty period could be pressed and did nothing) and is fixed on the branch.

Verdict: approve with nits. The PR stays a draft on hold: it is stacked on #3029 and #3016, and the owner has not said
to merge.

## Scope of Change

- Files changed: 23 (+1,015 / -78, excluding `web_app/src/lib/api.types.ts` and this review)
- Areas touched: api / web_app / web_docs / dbt_project
- Commits: `2a89e9e04` the feature; `b018ec201` an empty period can't be pressed; a merge of the review bot's commit

## CI Status

- PR conventions (linked issue): pass.
- Write pull_requests/pr-N-review.md: pass (the bot's file is replaced by this one).
- Frontend Build, Documentation Build, Backend Tests and API Types run only when a PR targets `main`. This one targets
  `feat/3025-al-topic-unit-readings`, so they were run locally (below).

## Scans (secrets, fabricated data, personal data, destructive data changes)

- **Secrets:** none in the diff.
- **Fabricated data in a served path:** none. The served code holds no figures. The numbers in the docs page are
  measured on the local warehouse on 10 December 2026, and the reviewer re-checked four topics against the test API.
- **Personal data:** none. The new mart holds counts, dates and places: no words and no names. It is published to the
  local `public` schema and selects no rows in the Neon build, like `topic_place_reading`.
- **Destructive data changes:** none. One new table; no existing model is changed or rebuilt.

## Strengths

- One meeting-grain table serves every period, and a test ties it to the all-time table, so there is no second set of
  counting rules.
- `available` keeps its meaning (the state has unit readings at any time), so an empty period is never taken for a
  state the readings don't cover.
- The period is in the URL, the title, the counts line and the API response. All time is left unsaid.
- The windows are the days and words the home cards already use (`/api/lenses`, `utils/homeWindow.ts`).

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

None.

### 🔵 Nits / suggestions (Minor)

1. **An empty period could be pressed and did nothing (fixed, `b018ec201`).** After the past 3 months held nothing
   and the map widened, the link still asked for the past 3 months, so pressing that option changed nothing. The
   periods tried and found empty are now struck through and not pressable (`WindowSwitch.tsx`, `emptyWindows`).
2. **While a new period loads, the switch stays on the period still drawn** (`TopicCountyMap.tsx`, `placeholderData`).
   The map is dimmed and the label matches the data on screen, so nothing is mislabeled. Left as is.
3. **The older all-time map is still reachable** where no period has a place to draw (only unclear or unplaced
   meetings) or the first request fails. That map has no switch and names no period, so it is not mislabeled. The docs
   now say so.
4. **A period whose only meetings match no county widens**, because the map has nothing to draw for it. Documented.
5. **`window_start` uses the server's date and has no upper bound.** The mart sets a future source date to unknown
   (#472), so no meeting is dated after today. No change.
6. **The dbt test compares counts and meeting dates, not `last_read_at` or the place attributes.** The reviewer
   compared `last_read_at` by hand: no difference. The two tables are separate models, so a test run between their
   rebuilds could fail; build both before testing.

## Repo-Rule Compliance

- Issue first (#3036, four parts), branch `feat/3036-topic-map-date-window`, Conventional Commits, `Closes #3036`.
- Transformations in dbt; the API adds up a served mart for the period asked. Explicit primary key and foreign key;
  ODCS contract generated (162 current).
- Scope label matches the active filter (`web_app/CLAUDE.md`): title, counts line, switch and URL move together.
- Trends are shares: a count for a period is a size. No title or sentence says a topic is rising or falling.
- Docs with the change: `web_docs/docs/development/topic-unit-readings.md`, `data-contracts.md`.
- No paid call. No Neon or Lakebase write. `scratch/` is not committed.

## Test Coverage

- dbt (local warehouse): `dbt run --select topic_meeting_reading`; `dbt test --select topic_meeting_reading
  assert_topic_meeting_reading_adds_up_to_places`: 6 of 6 pass.
- pytest: 110 passed (the two unit-reading routes, `packages/llm` unit reading, `packages/ingestion` reading units,
  `packages/datamodels`) and 28 passed (serving and contracts). `ruff check` clean on the changed files.
- Frontend: `tsc --noEmit` clean; vitest 2,312 of 2,312 on the first commit, and the 31 tests of the two files the
  fix touches after it.
- `web_docs` build passes (its 58 broken-link warnings are on other pages).
- Browser, headless, Alabama pages for short-term rentals and data centers: the default is the past 3 months; the
  switch changes the link, the title and the counts; a reload keeps the period; 0 failed requests.
- Not run: the widening path against a live state with an empty past 3 months (Alabama has none). It is covered by the
  component tests.

## Verdict

**approve-with-nits.** Do not merge yet: the PR is stacked on #3029 and #3016, both drafts on hold until the owner says
to merge.
