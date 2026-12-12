---
pr: 3388
branch: fix/3381-event-documents-follow-override
title: "fix(dbt): a reviewed YouTube attribution wins over a LocalView event's place in event_documents (#3381)"
author: jcbowyer
reviewed_at: 2026-12-12
reviewer: github-actions
head_sha: 302604d2cd7a0a88fbc6e9c5a6943405d42cbeb8
verdict: approve
---

# PR Review: fix(dbt): a reviewed YouTube attribution wins over a LocalView event's place in event_documents (#3381)

## Summary

Automated review (#648) for PR #3388 on `fix/3381-event-documents-follow-override`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/macros/repair_youtube_channel_attribution.sql`
- `dbt_project/models/intermediate/int_event_documents__source.sql`
- `dbt_project/tests/assert_event_documents_follow_youtube_override.sql`
- `web_docs/docs/data-sources/youtube-discovery.md`

## CI Status

See the PR checks on `302604d2cd7a`.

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
