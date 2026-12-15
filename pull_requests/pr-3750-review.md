---
pr: 3750
branch: perf/3697-dbt-statistics-and-time-limit
title: "perf(dbt): statistics on every built table and a 60-minute query limit"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: github-actions
head_sha: 299b42f8bacc3bf6173bea0198acc2ab9abed039
verdict: approve
---

# PR Review: perf(dbt): statistics on every built table and a 60-minute query limit

## Summary

Automated review (#648) for PR #3750 on `perf/3697-dbt-statistics-and-time-limit`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/dbt_project.yml`
- `dbt_project/macros/build_time_limit.sql`
- `dbt_project/macros/ensure_table_statistics.sql`
- `dbt_project/models/intermediate/int_transcript_keyword_topic.sql`
- `dbt_project/models/marts/event_documents.sql`
- `dbt_project/models/marts/meeting_passage_speaker.sql`
- `dbt_project/models/marts/recorded_meeting_year.sql`
- `dbt_project/models/marts/topic_meeting_year.sql`
- `dbt_project/tests/assert_built_tables_have_statistics.sql`
- `pull_requests/pr-3750-review.md`
- `tests/test_dbt_statistics_and_time_limit_3697.py`
- `web_docs/docs/development/dbt-warehouse-performance.md`

## CI Status

See the PR checks on `299b42f8bacc`.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets / credentials: clean (heuristic)
- Fabricated data / personal / destructive: see findings

## Strengths

- Automated scans found no secret/credential patterns in added lines.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None from automated heuristics.

### 🔵 Nit (Minor)

None from automated heuristics.

## Verdict

**approve**
