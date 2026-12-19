---
pr: 4725
branch: fix/2982-curated-topics-rel-test
title: "fix(dbt): use relationships test for curated_topics seed FK (#2982)"
author: jcbowyer
reviewed_at: 2026-12-19
reviewer: reviewer (read-only swarm agent)
verdict: approve
---

# PR Review: fix(dbt): use relationships test for curated_topics seed FK (#2982)

## Summary
Replaces the Postgres DDL `foreign_key` constraint on `topic_id -> ref('curated_topics')` in `dbt_project/models/marts/_schema_topic_openpublica_comment.yml` (+5/-4) with a dbt `relationships` test (matching `_schema_news_story.yml`), since `seeds.curated_topics` has no `UNIQUE(topic_id)` constraint (`Refs #2982`). Keeps the real Postgres FK to `openpublica_meeting_comment`.

## Scans
- **Secrets / Fabricated data / Neutrality / Privacy / Destructive changes / Owner gates:** Clean. Single-file YAML schema test update.
- **Conventions & sync:** Clean. Uses dbt v1.10+ `data_tests` + `arguments:` syntax matching `_schema_news_story.yml:51-55`. Branch `fix/2982-curated-topics-rel-test` (slug 23 chars), `Refs #2982`, Jira Attributes table (`READ` / `READ-3.1 (SCRUM-1582)` / `SCRUM-1769`), `jcbowyer`, sole open PR.

## Verification
- Full diff, `_schema_news_story.yml` convention, and open PR list inspected directly.
- Author reported prior `dev` run passed `unit_test topic_openpublica_comment_count_once_and_filters` (`0.85s`).
- Wait for CI checks to pass green before merging.

## Findings

### Blocking
None.

### Should fix
None.

### Nits
- Verify `topic_openpublica_comment`, `topic_place_comment`, and the new `relationships` test pass in the queued `dev` `dbt build` before closing `#2982`.
