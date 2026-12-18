---
sidebar_position: 58
title: Home topic request budget
description: The home page fetches only the shown topic's heavy paths; other topics wait (#3479).
---

# Home topic request budget

## Problem

On 2026-12-13 a cold home page load under load average 16 fired dozens of topic paths at once
(states, outcomes, timeline, caption-facts, upcoming, yoy). Several ran 50–210 s; the browser aborts
at 20 s (`REQUEST_TIMEOUT_MS`), and API workers died mid-request (`Child process … died`).

## What we do

- **Only the shown topic fetches.** While `?topic=` names a story other than data centers, the home
  hero does not call data-centers caption facts, map quotes, state counts, timeline, heat, or
  question reads (`homeDataCenterQueriesActive`, `HomeDataStories`). The card for the asked topic
  fetches its own paths. Prefetch on pill click still warms the next topic before the swap.
- **Data centers by default.** With no `?topic=` (or `topic=data-centers`), the data-centers paths
  run as before.
- **No national per-state quotes on a drilled state map (#3479).** A drilled state map quotes its
  counties (#2606), not the national per-state quotes. `HomeDataStories` already gated those for
  data centers (#3408); `HomeTopicStoryCard` and `HomeCandidateTopicCard` now gate
  `fetchTopicStates(id, { quotes_per_state: 3 })` with `enabled: !mapState` as well (showing the map
  error when `stateCounts` fails while `states` is disabled). `prefetchHeroTopic` skips national
  per-state quote prefetches when `stateCode` is set, and drops the unused `fetchTopicStanceMap`
  (`/state-map`) prefetch because the home hero reads `question-readings` (#3077), not `state-map`.
- **Event-loop offload for serve-time privacy redaction (#3479).** Auditing the home-page API routes
  (`topics.py`, `topic_yoy.py`, `topic_outcomes.py`, `topic_upcoming.py`, `topic_timeline.py`,
  `topic_caption_facts.py`, `topic_question_readings.py`, `data_centers.py`) confirmed they all use
  `asyncpg` (not synchronous `psycopg2`). However, every route returning verbatim meeting text passes
  through `redact_response` (`api/privacy_redaction.py`), which ran `NameRedactor.redact` regexes
  synchronously on the uvicorn event loop. On a quiet Linux VM, redacting 150 quotes takes ~242 ms
  (534 chars each) to ~954 ms (2,670 chars each) of pure CPU per response — seconds under load average
  16, enough to starve uvicorn's health check and kill workers (`Child process … died`).
  `redact_response` now snapshots the officials index and runs `redact_payload` in a worker thread
  via `asyncio.to_thread`, and `topic_outcomes` deep-copies its `cached_call` model before redacting
  so concurrent cache hits never mutate the same object across threads.
- **Still open on #3479:** run a 40-parallel cold home-page load test against live Postgres to confirm
  no `Child process … died` and under 20 s load under CPU pressure, and check whether `SharedDiskCache`
  file I/O in `core_lib/http/response_cache.py` adds latency on contended disks.

## Read first

- `web_app/src/utils/homeTopic.ts` (`homeDataCenterQueriesActive`)
- `web_app/src/components/home/HomeDataStories.tsx`
- `web_app/src/components/home/HomeTopicStoryCard.tsx`
- `web_app/src/components/home/HomeCandidateTopicCard.tsx`
- `web_app/src/utils/heroPrefetch.ts`
- `web_app/src/hooks/useStoryScope.ts` (`enabled`)
- `api/privacy_redaction.py` (`redact_response`)
- `api/routes/topic_outcomes.py` (`topic_outcomes`)
- Issue [#3479](https://github.com/getcommunityone/open-navigator/issues/3479)
