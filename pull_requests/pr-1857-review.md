---
pr: 1857
branch: fix/1776-topic-places-add-missing
title: "fix(dbt): topic_place_meeting adds the topics that have no rows, so their maps show counties and towns"
author: jcbowyer
reviewed_at: 2026-12-04
reviewer: coordinator (Claude Opus 5.5)
verdict: approve-with-nits
---

# PR Review

Refs #1776. The place table becomes an append-only incremental that adds missing topics. It is on the protected list, and a read-only replay shows a rebuild from scratch would shrink the six topics already placed, so this keeps their rows.

## Checks

- `dbt parse` is clean.
- A read-only replay gives the counts per topic.

## Scans

All four clean. No data is removed: rows are only added.

## Findings

No blocking or important findings.

Nits:

1. The six old topics keep stale rows, including any from channels flagged since they were built. The #1771 cleanup removes those by video.
2. A topic that later gains places is not refreshed. The table only fills topics that are missing.

## Verdict

approve-with-nits.
