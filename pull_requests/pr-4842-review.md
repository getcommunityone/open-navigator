---
pr: 4842
branch: perf/3479-yoy-has-story-exists
title: "perf(api): replace topic_yoy live_ids seq scan with EXISTS (#3479)"
author: jcbowyer
reviewed_at: 2026-12-20
reviewer: reviewer (read-only swarm agent)
verdict: approve
---

# PR Review: perf(api): replace topic_yoy live_ids seq scan with EXISTS (#3479)

## Summary
Replaces the `live_ids` CTE (`SELECT DISTINCT topic_id FROM topic_transcript_link UNION ...`) in `api/routes/topic_yoy.py` (+5/-7) with a correlated `EXISTS (SELECT 1 FROM topic_transcript_link l WHERE l.topic_id = c.topic_id)` short-circuited by `c.source = 'curated'` and `c.query_id = {dc_slug}`. Adds `test_yoy_sql_checks_has_story_via_exists_not_distinct_scan` in `tests/test_api_topic_yoy.py` (+7) and updates `web_docs/docs/development/home-topic-request-budget.md` (+8/-3) with `EXPLAIN ANALYZE` timings. Refs #3479.

## Scans
- **Secrets / Fabricated data / Neutrality / Privacy / Destructive changes / Owner gates:** Clean. Pure query-plan fix, unit test, and doc update.
- **Correctness & conventions:** Clean. Exact logical equivalence for `has_story` (`has_story_true = 68`). Branch `perf/3479-yoy-has-story-exists` (slug 20 chars), `Refs #3479`, Jira Attributes table (`2026-Q4/TRIAGE` / `SCRUM-2272`), `jcbowyer`, docs updated in same PR, no overlap with open PRs `#4761`/`#4763`/`#4833`/`#4838`/`#4840`.

## Verification
- Full diff and open PR list inspected directly.
- Author reported: `yoy_sql` `53,673.4 ms` → `8,804.7 ms` cold / `400.9 ms` warm (`SubPlan 2` `0.4 ms`, `rows=143`, `has_story_true=68`), `pytest` (`18 passed, 2 skipped`), `ruff` clean.
- Wait for CI checks to pass green before merging.

## Findings

### Blocking
None.

### Should fix
None.

### Nits
None.
