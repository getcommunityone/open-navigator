---
pr: 4034
issue: 2625
verdict: approve-with-nits
reviewed_at: 2026-12-16
---

# PR #4034 Review (`perf/2625-topic-meetings-city-limit1`, closes #2625)

## Summary
- Pushes `AND r.video_id IN (SELECT video_id FROM scoped)` from `lean` into `v4_axis` via optional `extra_where` on `v4_stance_ctes()` (`api/topic_readings.py`, `api/routes/topics.py`), so Postgres uses `proposition_meeting_reading(video_id)` instead of scanning and aggregating ~68,783 rows nationwide.
- Adds dbt-managed btree index `indexes=[{'columns': ['topic_transcript_link_id'], 'type': 'btree'}]` to `dbt_project/models/marts/meeting_passage_speaker.sql` (#2900).
- Adds regression assertion in `tests/test_api_topic_readings.py`.

## Scans
- Secrets / credentials: clean.
- Fabricated data: clean.
- Personal data / privacy: clean.
- Destructive or bulky data changes: clean.

## Findings
- **Blocking:** None.
- **Should fix:** None.
- **Nits:**
  - `api/topic_readings.py`: document `extra_where` as trusted SQL starting with `AND`.
  - `tests/test_api_topic_readings.py`: could also assert `TopicSide.all` + `'all'`.
  - `dbt_project/macros/publish_public_serving.sql`: `table_indexes` for materialize mode doesn't list `meeting_passage_speaker(topic_transcript_link_id)` (out of scope for local view mode).

## Verification
- `EXPLAIN (ANALYZE, BUFFERS)` on local `open_navigator` (topic `100018`, `state=AL`, `side=council`, `proposition=all`, `sort=people`, `limit=1`): Baldwin County 989 ms → 142 ms (7.0×), Birmingham 1,033 ms → 127 ms (8.1×), Fairhope ~1,000 ms → 128 ms, Irondale ~1,000 ms → 166 ms; 100% identical items and counts.
- `pytest -q tests/test_api_topic_readings.py tests/test_api_topic_said.py` — 92 passed.
