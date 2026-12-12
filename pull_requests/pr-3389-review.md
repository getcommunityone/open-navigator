---
pr: 3389
branch: fix/3387-event-follows-override
title: "fix(dbt): LocalView events in public.event take a reviewed YouTube attribution's place (#3387)"
author: jcbowyer
reviewed_at: 2026-12-12
reviewer: github-actions
head_sha: 67e7720fc7fdaeb40fdee961ce21bfa5ecd00249
verdict: approve
---

# PR Review: fix(dbt): LocalView events in public.event take a reviewed YouTube attribution's place (#3387)

## Summary

Automated review (#648) for PR #3389 on `fix/3387-event-follows-override`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/macros/repair_youtube_channel_attribution.sql`
- `dbt_project/models/marts/event.sql`
- `dbt_project/tests/assert_event_follows_youtube_override.sql`
- `web_docs/docs/data-sources/youtube-discovery.md`

## CI Status

See the PR checks on `67e7720fc7fd`.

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
