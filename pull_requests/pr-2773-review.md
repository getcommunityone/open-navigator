---
pr: 2773
branch: feat/2758-wikipedia-infobox-websites
title: "feat(ingestion): official websites from Wikipedia infoboxes, matched on GNIS id (#2758)"
author: jcbowyer
reviewed_at: 2026-12-09
reviewer: github-actions
head_sha: 59e39f1178ae231b43fa9d2719e99a4b216a7790
verdict: approve
---

# PR Review: feat(ingestion): official websites from Wikipedia infoboxes, matched on GNIS id (#2758)

## Summary

Automated review (#648) for PR #2773 on `feat/2758-wikipedia-infobox-websites`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/models/intermediate/_intermediate.yml`
- `dbt_project/models/intermediate/int_jurisdiction_websites.sql`
- `dbt_project/models/marts/jurisdiction_mapping_analysis.sql`
- `dbt_project/models/marts/jurisdictions.sql`
- `dbt_project/models/staging/_sources_wikipedia.yml`
- `packages/ingestion/src/ingestion/wikipedia/__init__.py`
- `packages/ingestion/src/ingestion/wikipedia/infobox_websites.py`
- `packages/ingestion/tests/test_wikipedia_infobox_websites_2758.py`
- `web_docs/docs/data-sources/jurisdiction-website-matching.md`

## CI Status

See the PR checks on `59e39f1178ae`.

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
