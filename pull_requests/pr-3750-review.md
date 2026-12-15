---
pr: 3750
branch: perf/3697-dbt-statistics-and-time-limit
title: "perf(dbt): statistics on every built table and a 60-minute query limit"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: github-actions
head_sha: 299b42f8bacc3bf6173bea0198acc2ab9abed039
verdict: approve-with-nits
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

**approve-with-nits**

## Coordinator review

Reviewed by the authoring session on 2026-12-15 against `.claude/review-rubric.md`; not an independent read.

- **Output unchanged:** old and new SQL for `topic_meeting_year` (450,245 rows) and `recorded_meeting_year` (14,448 rows) compared with `EXCEPT ALL` both ways: 0 differences.
- **A third table, added after the first review:** `int_openpublica_summary__topic` (41,797 rows), compared the same way: 0 differences; 9 min 51 s new, 14 min 33 s old on a busy machine.
- **CodeQL alert fixed:** the static test's regex could backtrack. It is now a bracket scan, which is also what found the third table.
- **Hook proven in this project:** `dbt run --select student_event_video` rebuilt the table that caused #3697, and its column statistics were there afterwards (0 before).
- **Found while checking, fixed here:** an ANALYZE that is cut off keeps `reltuples` but loses the column statistics. The first version of the run-operation and the test looked only at `reltuples` and missed 10 tables. Both now check `pg_statistic`, and the run-operation commits after each table.
- **Locks:** the statistics hook runs after commit, so it doesn't extend the table swap's exclusive lock.
- **Other targets:** the hooks also run on `neon` and on the weekly edition's target. Not tested there. From the Postgres documentation, ANALYZE on a table the role doesn't own warns and skips.
- **Limit is per statement:** tests and run-end hooks have none. Documented.

🔵 Nit: the time limit for three slow models (2 to 4 hours) comes from past run times, before the #3642 fixes; lower them once new times are known.

Verdict stays **approve-with-nits**.
