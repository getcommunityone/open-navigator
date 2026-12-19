---
pr: 4726
branch: perf/4724-topic-bill-match-anchor-join
title: "perf(dbt): replace 16KB all_regex in int_topic_bill_match with anchor-token hash join"
author: jcbowyer
reviewed_at: 2026-12-19
reviewer: github-actions
head_sha: b79b44f1944f1f8d5e60de20a4af8885c24ea83b
verdict: approve
---

# PR Review: perf(dbt): replace 16KB all_regex in int_topic_bill_match with anchor-token hash join

## Summary

Automated review (#648) for PR #4726 on `perf/4724-topic-bill-match-anchor-join`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/models/intermediate/int_topic_bill_match.sql`
- `tests/db/test_topic_bill_match_anchor_join_4724.py`
- `web_docs/docs/development/topic-legislation-map.md`

## CI Status

See the PR checks on `b79b44f1944f`.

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
