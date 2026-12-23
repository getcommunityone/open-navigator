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
- **Event-loop offload for `SharedDiskCache` I/O (#3479).** Auditing `packages/core-lib/src/core_lib/http/response_cache.py`
  found that `ResponseCacheMiddleware` called `SharedDiskCache.get` (disk read up to 4 MB + JSON header parse),
  `SharedDiskCache.put` (temp file write + `os.replace` + `_prune_size()` directory `stat` scan), and
  `SharedDiskCache.prune_other_versions` (directory scan + unlink) synchronously on the uvicorn event loop.
  All three now run via `asyncio.to_thread(...)`, verified by `test_shared_disk_cache_ops_do_not_block_event_loop`.
- **Live `dev` benchmark (2026-12-19, load average `19.87`):**
  - Cold sequential single requests against local `dev` Postgres:
    - `GET /api/topics/100001/states?quotes_per_state=3`: `10.965 s` (`196 KB`)
    - `GET /api/topics/100003/states?quotes_per_state=3`: `2.674 s` (`199 KB`)
    - `GET /api/topics/yoy`: **`17.783 s`** (`3.2 KB` — near the 20 s browser abort even cold single-request)
    - `GET /api/topics/homelessness-and-shelters/outcomes`: `1.672 s` (`5.8 KB`)
    - `GET /api/topics/data-centers/caption-facts`: **`14.438 s`** (`10.3 KB`)
  - Warm 20-parallel mixed home burst: **`0.297 s` total**, all 20 HTTP `200` (`149–179 ms` each).
- **Index-only `has_story` lookup on `GET /api/topics/yoy` (#3479).** `EXPLAIN ANALYZE` on 2026-12-19 found
  that computing `has_story` via `SELECT DISTINCT topic_id FROM topic_transcript_link` ran a parallel sequential
  scan over ~1.68 M rows (**`38.6 s`** of a **`53.7 s`** execution). Replacing it with a correlated
  `EXISTS (SELECT 1 FROM topic_transcript_link l WHERE l.topic_id = c.topic_id)` uses the `(topic_id, state_code)`
  index-only scan (`0.006 ms × 67` curated loops = **`0.4 ms`** warm, **`56 ms`** cold), cutting `yoy_sql` from
  `53.7 s` to **`8.8 s` cold / `0.40 s` warm** with the identical `68` `has_story=true` rows.
- **40-parallel load test (#3479, 2026-12-23).** Against the local multi-worker API (load average ~5 on 8 cores),
  two bursts of 40 parallel mixed home calls (`/api/topics/yoy`, `caption-facts`, `/api/topics/100001/states`,
  `yoy?source=curated`, `/api/health`) returned **40 of 40 HTTP `200`**: the first (cold) burst in up to `4.5 s`, the
  second in up to `0.09 s`. `logs/api.log` holds **0** `Child process … died` lines. The load average was below the core
  count, so the 50 s+ cold case from 2026-12-13 was not re-created; the blocking work it came from is offloaded
  (PRs #4836, #4842).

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
