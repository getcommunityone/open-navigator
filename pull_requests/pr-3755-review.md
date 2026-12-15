---
pr: 3755
branch: perf/3533-topic-outcome-count
title: "perf(api): precompute /outcomes national and state counts in topic_outcome_count"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: github-actions
head_sha: 1664442e53a48a4ad91b9fcfa51187c7898a03c9
verdict: approve
---

# PR Review: perf(api): precompute /outcomes national and state counts in topic_outcome_count

## Summary

Automated review (#648) for PR #3755 on `perf/3533-topic-outcome-count`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/topic_outcomes.py`
- `dbt_project/contracts/products/open-navigator-public-api.odps.yaml`
- `dbt_project/contracts/topic_outcome_count.odcs.yaml`
- `dbt_project/macros/ensure_search_indexes.sql`
- `dbt_project/macros/publish_public_serving.sql`
- `dbt_project/models/marts/_schema_topic_outcome_count.yml`
- `dbt_project/models/marts/topic_outcome_count.sql`
- `tests/test_api_topic_outcomes.py`
- `web_docs/docs/development/topic-outcome-count.md`

## CI Status

See the PR checks on `1664442e53a4`.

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
