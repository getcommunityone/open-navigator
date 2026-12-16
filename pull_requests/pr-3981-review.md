---
pr: 3981
branch: fix/3979-shelter-card-on-topic
title: "fix(web_app): drop a shelter card when the topic changes"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: coordinator (no nested subagent)
verdict: approve-with-nits
---

# PR Review: fix(web_app): drop a shelter card when the topic changes

## Summary

The home map stays mounted when the reader changes topic, so a shelter card opened on Homelessness and shelters stayed in the left column under So far and What happens next on Entertainment. `topicPlaceCard` draws that card only when every place belongs to the topic on screen, and the map clears a card that does not. A fresh load with no open place shows no card. The change is small, the tests cover the switch and a fresh Entertainment load, and the docs note is in the data-stories guide. Verdict: approve with one nit.

## Scope of Change

- Files changed: 8 (+150 / −20), plus this review file
- Areas touched: web_app, web_docs
- Commits: `678938798` fix(web_app): drop a shelter card when the topic changes
- Range reviewed: `cd6bf516a..678938798`

## CI Status

| Check | Status |
|---|---|
| Frontend Build | not confirmed green (one-shot after this review is pushed; do not poll) |
| Documentation Build | not confirmed green |
| Backend Tests | not confirmed green |
| API Types | not confirmed green |
| PR conventions | not confirmed green |

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: clean. No keys, tokens, or credentialed URLs in the diff.
- Fabricated data: clean. No civic counts, dollar amounts, or fallback numbers in a served path. The test uses the shelter name from the issue as a label, not a statistic.
- Personal data: clean. The card still shows only the public shelter record the map already held. Nothing new is stored or logged.
- Privacy and data ethics: clean. No private-person enrichment, no minor, no scraper change.
- Destructive or bulky data: clean. No cache deletion, no warehouse change.

## Strengths

- The first paint drops the card (`topicPlaceCard` returns null) instead of waiting for an effect, so Entertainment does not flash the shelter.
- The same gate is on the national map, the drilled state map, and the story county map, all of which keep site-card state while the topic changes.
- The hook sits above the loading returns in `StoryStatesMap` and `StoryCountyMap`, so the hook count does not change when the map finishes loading.
- Docs in `web_docs/docs/guides/data-stories.md` say what the reader sees.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

None.

### 🔵 Nits / suggestions (Minor)

- `web_app/src/components/home/topicPlaceCard.test.tsx` renders the column through `topicPlaceCard` directly. It would still pass if a map stopped calling `useTopicPlaceSites`. The repo's tests have no DOM environment (`renderToStaticMarkup`), and the function is what the maps paint, so this is not blocking. A later test that renders the drilled map with a stale shelter and an Entertainment slug would lock the wiring.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Pass | Branch `fix/3979-shelter-card-on-topic`. PR says `Closes #3979`. Issue has Problem, Done when, Contract, Read first. Cause is a comment on the issue. |
| Conventional Commits | Pass | `fix(web_app): drop a shelter card when the topic changes` |
| No fabricated data | Pass | See scans |
| New Python in `packages/` | Pass | No Python added |
| dbt for transformations | Pass | No SQL |
| Naming | Pass | No new tables. No `dim_` / `fact_` |
| Keys | Pass | No new public model |
| Calendar years | Pass | No year columns |
| Scope label matches filter | Pass | The place card follows the topic on screen |
| Match evidence on filtered tiles | Pass | No search tiles |
| Docs | Pass | `web_docs/docs/guides/data-stories.md` |
| Telemetry and logging | Pass | No new logging |
| Tests | Pass | Switch and fresh load covered |
| Shared libraries | Pass | No `packages/` change |

## Test Coverage

- `topicPlaceCard.test.tsx`: fresh Entertainment load has no shelter card; switching from Homelessness and shelters drops the open shelter.
- `mapLayer.test.ts`: a shelter stays on Homelessness and shelters; a shelter, job center, or data center site is dropped on Entertainment; a job center stays on Jobs; a data center site stays on Data centers and a shelter does not.
- Ran locally: those files plus `SiteCard.test.tsx`, `topicMapProps.test.tsx`, `StoryStatesMap.officialAction.test.tsx`, `StoryStatesMap.share.test.tsx`, `StoryCountyMap.legend.test.tsx`, `HomeStoryMap.test.tsx`, `ChartFrame.test.tsx` (72 tests passed). `tsc --noEmit` in `web_app` exited 0.
- Not run: a browser pass of the live Georgia Entertainment page. The app tests have no DOM environment, so the column was checked as static markup.

## Verdict

approve-with-nits. Nothing must change before merge. Required CI was not confirmed green on this review commit, so the PR stays open until those checks pass.
