---
pr: 5352
branch: fix/5335-topic-link-place-test
title: "fix(dbt): respect int_transcript_place_correction in assert_topic_link_place_matches_keyword_topic"
author: jcbowyer
reviewed_at: 2026-12-25
reviewer: Independent Reviewer PR 5352 (pro)
head_sha: 7a1b951d0390458aca89d0614dc2e56581cb2617
verdict: approve-with-nits
---

# PR Review: fix(dbt): respect int_transcript_place_correction in assert_topic_link_place_matches_keyword_topic

## Summary

Independent review against `.claude/review-rubric.md` for PR #5352 on `fix/5335-topic-link-place-test`
(closes #5335, Jira `SCRUM-3088`, story `CORE-4.1`), refining the automated heuristic review.

## Scope of Change

- `dbt_project/tests/assert_topic_link_place_matches_keyword_topic.sql`
- `tests/db/test_topic_link_sync_4667.py`
- `web_docs/docs/development/incremental-nightly-build.md`

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets / credentials: clean
- Fabricated data in served path: clean (`api/` and `web_app/src/` untouched; sample rows live only in `tests/db/`)
- Personal data / privacy & data ethics: clean
- Nonprofit & neutral: clean
- Destructive or bulky data changes: clean

## Contract & SQL Verification

- Matches the `#5237` place contract verbatim across `int_transcript_keyword_topic.sql`, `keyword_topic_sync.sql`,
  `topic_transcript_link.sql`, and `topic_link_sync.sql`.
- Join cardinality safe: `int_transcript_place_correction` has grain one row per `video_id` (unique index + tests);
  `event_documents` has `unique_key='video_id'` filtered to `document_type = 'transcript'`.
- NULLs and casts safe: `is distinct from` handles NULL `jurisdiction_name`; `pc.state_code` is `::text`, so
  `coalesce(pc.state_code, d.state_code)` resolves to `text`.
- DAG and selectors safe: singular test is a leaf node, excluded from `nightly_meetings_topic_nightly`, and
  `hosting.topic_nightly.NIGHTLY_MODELS` builds `int_transcript_place_correction` before the topic scan and links.

## Verification

- `ruff check tests/db/test_topic_link_sync_4667.py` — passed
- `REQUIRE_DB_TESTS=1 pytest -o cache_dir=/tmp/pytest-cache-5335 -q tests/db/test_topic_link_sync_4667.py` — `5 passed`
- `hosting.dbt_guard --wait-minutes 5 -- test --select assert_topic_link_place_matches_keyword_topic --target-path /tmp/dbt-target-5335 --log-path /tmp/dbt-logs-5335` — `1 of 1 PASS` in 62.41s (`PASS=18 WARN=0 ERROR=0 SKIP=0`, 17 project hooks + 1 test; down from `11,841` failing rows)

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None.

### 🔵 Nit (Minor)

- `tests/db/test_topic_link_sync_4667.py:142-160`: Optional coverage gap — no plain passing row without a correction
  (`pc` NULL, `x = l = d`), and no `jurisdiction_name` or link-vs-keyword (`x != l`) case (the latter two predate #5335).
- `dbt_project/tests/assert_topic_link_place_matches_keyword_topic.sql:10`: `coalesce(pc.state_code, d.state_code) as doc_state`
  is uncast in `SELECT` while the `WHERE` clause casts `::text`; harmless because `pc.state_code` is already `text`.
- `tests/db/test_topic_link_sync_4667.py:1`: Module docstring only mentions `#4667` (pre-existing).

## Verdict

**approve-with-nits**
