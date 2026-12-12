---
pr: 3383
branch: feat/3264-meeting-mentions
title: "feat(llm): code finds the places, roads, businesses and officials each meeting turn mentions, free (#3264)"
author: jcbowyer
reviewed_at: 2026-12-12
reviewer: github-actions
head_sha: 60053ff4968f4675dc8d2293c73d4c77f94e561c
verdict: approve
---

# PR Review: feat(llm): code finds the places, roads, businesses and officials each meeting turn mentions, free (#3264)

## Summary

Automated review (#648) for PR #3383 on `feat/3264-meeting-mentions`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/contracts/meeting_reading_mention.odcs.yaml`
- `dbt_project/contracts/products/open-navigator-public-api.odps.yaml`
- `dbt_project/macros/publish_public_serving.sql`
- `dbt_project/models/marts/_schema_meeting_reading.yml`
- `dbt_project/models/marts/meeting_reading_mention.sql`
- `dbt_project/models/staging/_staging.yml`
- `dbt_project/models/staging/meetings/stg_meeting_mention.sql`
- `dbt_project/tests/assert_meeting_reading_mention_no_private_full_name.sql`
- `packages/hosting/src/hosting/neon/sync_public_to_neon.py`
- `packages/llm/pyproject.toml`
- `packages/llm/src/llm/mentions/__init__.py`
- `packages/llm/src/llm/mentions/extract.py`
- `packages/llm/src/llm/mentions/gazetteer.py`
- `packages/llm/src/llm/mentions/load.py`
- `packages/llm/src/llm/mentions/patterns.py`
- `packages/llm/src/llm/mentions/tests/test_mentions.py`
- `web_docs/docs/development/meeting-mentions.md`

## CI Status

See the PR checks on `60053ff4968f`.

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
