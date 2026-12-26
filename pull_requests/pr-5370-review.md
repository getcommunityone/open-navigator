---
pr: 5370
branch: fix/5369-dc-localview-copy-test
title: "fix(dbt): respect deduplicated copies in assert_data_center_mentions_include_localview_2931"
author: jcbowyer
reviewed_at: 2026-12-25
reviewer: Independent Reviewer PR 5370 (pro)
head_sha: 88311f271
verdict: approve-with-nits
---

# PR Review: fix(dbt): respect deduplicated copies in assert_data_center_mentions_include_localview_2931

## Summary

Independent review against `.claude/review-rubric.md` for PR #5370 on `fix/5369-dc-localview-copy-test`
(closes #5369, Jira `SCRUM-3108`, story `CORE-3.3`), refining the automated heuristic review.

## Scope of Change

- `dbt_project/tests/assert_data_center_mentions_include_localview_2931.sql`
- `tests/db/test_data_center_localview_copy_5369.py`
- `web_docs/docs/development/data-center-meeting-lean.md`

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets / credentials: clean
- Fabricated data in served paths: clean (synthetic IDs live only in `tests/db/`)
- Personal data / privacy & data ethics: clean
- Nonprofit & neutral: clean
- Destructive or bulky data changes: clean

## Contract & SQL Verification

- Matches `#5241` (`#3010`) deduplication intent in `data_center_meeting_mention.sql`: checking `d.video_id = r.video_id`
  and `m.video_id = d.other_id` without filtering `d.is_shorter` covers both directions (shorter copy dropped on tie,
  and longer unread copy dropped when shorter twin is Jev-read).
- `NOT EXISTS` with `INNER JOIN` on `=` prevents row multiplication and avoids `NOT IN` NULL-poisoning.
- `int_meeting_copy__youtube_direct` is `materialized='ephemeral'` over materialized tables, so dbt compiles it into
  a CTE without view-drop risk (`#1884`). It contains only YouTube IDs, so `m.video_id = d.other_id` cannot match
  `'openpublica:...'` rows.
- Regression test covers direct match, deduplicated twin present, paired recordings both missing, and unpaired missing.
- Doc update accurately matches the SQL and `#3010` / `#5369` references.

## Verification

- `ruff check tests/db/test_data_center_localview_copy_5369.py` — passed
- `REQUIRE_DB_TESTS=1 pytest -o cache_dir=/tmp/pytest-cache-5369 -q tests/db/test_data_center_localview_copy_5369.py` — `1 passed`
- `hosting.dbt_guard --wait-minutes 5 -- test --select assert_data_center_mentions_include_localview_2931 --target-path /tmp/dbt-target-5369 --log-path /tmp/dbt-logs-5369` — `1 of 1 PASS` in `4.23s` (`PASS=18 WARN=0 ERROR=0 SKIP=0`, 17 project hooks + 1 test; down from `77` failing rows)

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None.

### 🔵 Nit (Minor)

1. `dbt_project/tests/assert_data_center_mentions_include_localview_2931.sql:24-29`: Omits the `#3010` preferred-twin
   tie-breaker (matches `data_center_meeting_lean.sql`'s `copy_of` check and still confirms the meeting is listed).
2. `dbt_project/tests/assert_data_center_mentions_include_localview_2931.sql:24-29`: Theoretical non-clique 3+ video
   chain (`A`→`B`→`C` with `(A, C)` score `< 0.40`) is not handled by a direct-pair lookup (did not occur on the warehouse).
3. `tests/db/test_data_center_localview_copy_5369.py:69-74`: Only tests `is_shorter = true` for the kept-twin case;
   adding an `is_shorter = false` row would explicitly lock down both directions.
4. Commit `88311f271` has no `Co-Authored-By:` trailer (if agent-authored).

## Verdict

**approve-with-nits**
