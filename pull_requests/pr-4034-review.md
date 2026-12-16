---
pr: 4034
issue: 2625
verdict: approve-with-nits
reviewed_at: 2026-12-16
---

# PR #4034 Review (`perf/2625-topic-meetings-city-limit1`, closes #2625)

## Summary
- Pushes `AND r.video_id IN (SELECT video_id FROM scoped)` into `v4_axis` inside `api/topic_readings.py:v4_stance_ctes()` (used by `api/routes/topics.py:_lean_v4_cte()`) so single-place `/api/topics/{id}/meetings` queries filter `proposition_meeting_reading` via its existing `video_id` index before `GROUP BY` instead of aggregating all ~68.8k rows nationwide.
- Adds dbt-managed btree index `indexes=[{'columns': ['topic_transcript_link_id'], 'type': 'btree'}]` to `dbt_project/models/marts/meeting_passage_speaker.sql` (#2900).
- Verified `EXPLAIN (ANALYZE, BUFFERS)` and result equivalence on local `open_navigator` across 4 Alabama places (`topic_id=100018`, `state=AL`, `side=council`, `proposition=all`, `sort=people`, `limit=1`):
  - Baldwin County: 989.3 ms → **141.8 ms** (7.0×)
  - Birmingham: 1,032.6 ms → **127.3 ms** (8.1×)
  - Fairhope: ~1,000 ms → **128.2 ms**
  - Irondale: ~1,000 ms → **166.0 ms**
  - All 4 returned 100% identical items and counts.

## Scans
- Secrets / credentials: clean.
- Fabricated data: clean.
- Personal data / privacy: clean.
- Destructive or bulky data changes: clean.

## Findings & Resolution

### Blocking
None.

### Should-fix
1. **Incremental index application on `meeting_passage_speaker`:** Noted that `dbt-postgres` applies `indexes` on `--full-refresh` or initial creation; the query-level `v4_axis` pushdown alone already achieves 127–166 ms (well under the 500 ms target) on the live warehouse without waiting for a full refresh, and the dbt-managed index ensures future rebuilds also avoid the ~60 ms seq scan on `meeting_passage_speaker`.
2. **PR description `EXPLAIN ANALYZE`:** Updated PR #4034 description with the full before/after `EXPLAIN ANALYZE` table.

### Nits (resolved in follow-up commit)
- Documented in `api/topic_readings.py:v4_stance_ctes` that `extra_where` must be a trusted static SQL predicate with a leading `AND`.
- Expanded `test_said_sql_routes_v1_and_v4` in `tests/test_api_topic_readings.py` to verify pushdown across all three `TopicSide` values (`public`, `council`, `all`).

## Verification
- `pytest -q tests/test_api_topic_readings.py tests/test_api_topic_said.py` — 92 passed.
- `ruff check` on changed Python files — clean.
