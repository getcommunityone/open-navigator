---
pr: 4641
branch: perf/2698-incremental-topic-bill-match
title: "perf(dbt): make topic_legislation_bill keyword and scope matching incremental"
author: jcbowyer
reviewed_at: 2026-12-18
reviewer: github-actions
head_sha: d79f40df74171bd3a50d7e4e7d506fbd1700d3ed
verdict: approve
---

# PR Review: perf(dbt): make topic_legislation_bill keyword and scope matching incremental

## Summary

Automated review (#648) for PR #4641 on `perf/2698-incremental-topic-bill-match`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/macros/topic_bill_match_sync.sql`
- `dbt_project/models/intermediate/_schema_int_topic_bill_match.yml`
- `dbt_project/models/intermediate/int_topic_bill_match.sql`
- `dbt_project/models/intermediate/int_topic_bill_match_hash.sql`
- `dbt_project/models/marts/topic_legislation_bill.sql`
- `dbt_project/selectors.yml`
- `tests/db/test_topic_bill_match_incremental_2698.py`
- `web_docs/docs/development/topic-legislation-map.md`

## CI Status

See the PR checks on `d79f40df7417`.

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
