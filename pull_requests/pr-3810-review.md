---
pr: 3810
branch: perf/2276-spoken-date-incremental
title: "perf(dbt): read only new transcripts' openings in int_event_meeting__spoken_date"
author: claude (cloud worker 9)
reviewed_at: 2026-12-15
reviewer: data-dbt-specialist subagent (read-only) and coordinator
verdict: approve-with-nits
---

# PR Review: perf(dbt): read only new transcripts' openings in int_event_meeting__spoken_date

## Summary
Makes `int_event_meeting__spoken_date` incremental (delete+insert on `video_id`), with a `transcript_last_updated` mark, a
post_hook that drops rows whose transcript was replaced by one that states no date, and a guard for the upgrade from the
old table. The reviewer found three should-fix items, all fixed in the second commit and retested on a scratch Postgres.
Grain, key and the served columns are unchanged. Held for a dbt rebuild (`hold: dbt rebuild`). Approve with nits.

## Scope of Change
- Files changed: 4 (model, schema yml, new macro, one docs paragraph)
- Areas touched: dbt_project, web_docs
- Commits:
- a0a699a fix(dbt): look back a day and drop unmarked leftovers in int_event_meeting__spoken_date (#2276)
- ca7e24a perf(dbt): read only new transcripts' openings in int_event_meeting__spoken_date (#2276)
- Range reviewed: `a40d677..a0a699a`

## CI Status
| Check | Status |
|---|---|
| Required checks | not affected by dbt files; read on the head commit. No dbt job in CI. |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean. Fabricated data: clean. Personal data: clean.
- Destructive data changes: the post_hook deletes rows **of this intermediate model only**, rows a full rebuild would not
  produce either. No bronze or served table is touched. Clean.

## Strengths
- Behaviour checked end to end on a scratch Postgres 16: full build, incremental (new, replaced-with-date,
  replaced-without-date, late-committed row), the upgrade from the old table shape, and equality with `--full-refresh`.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking): all fixed
1. Rows committed late (bronze `last_updated` is the loader's transaction start, `ingestion/youtube/events.py`)
   could fall below the mark. Fixed: the read looks back one day from the mark.
2. After the upgrade, leftover rows with a null mark were never dropped. Fixed: the hook also drops null-mark rows
   whose video has a dated transcript in bronze.
3. The mark moves only on transcripts that state a date, so undated new transcripts are re-read until one does. This
   costs some speed, not correctness, and is now documented in the model.
### 🔵 Nits / suggestions (Minor)
- A transcript stored with a null `last_updated` is never read incrementally (the column defaults to now, so it's
  unlikely). A full refresh reads it.
- A transcript deleted from bronze keeps its row until a full refresh. This is documented in the model and the yml.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Pass | `perf/2276-…`, `Closes #2276` |
| Conventional Commits | Pass | |
| dbt for transformations | Pass | |
| Keys | Pass | `video_id` unique/not_null tests kept |
| Downstream checked | Pass | only `meeting_date_review`, which selects columns by name |
| Docs | Pass | openpublica.md "Meeting dates" updated |

## Test Coverage
`dbt parse` passes. Scratch-Postgres runs as listed above. Not run: the warehouse comparison of row counts and timing
against today's table. After merge, run it once with `--full-refresh`.

## Verdict
approve-with-nits. Held for the owner's dbt rebuild; not merged by the agent.
