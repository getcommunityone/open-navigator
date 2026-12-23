---
pr: 5130
branch: fix/4678-regional-channels
title: "fix(meetings): place 671 meetings from three regional channels by their titles"
author: jcbowyer
reviewed_at: 2026-12-23
reviewer: github-actions
head_sha: 8b82200493cdacd8b6f77a3ea739ffc836d00cd1
verdict: approve
---

# PR Review: fix(meetings): place 671 meetings from three regional channels by their titles

## Summary

Automated review (#648) for PR #5130 on `fix/4678-regional-channels`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/seeds/youtube_channel_attribution_override.csv`
- `dbt_project/tests/assert_recorded_meeting_small_town_4678.sql`
- `web_docs/docs/development/youtube-channel-rules.md`

## CI Status

See the PR checks on `8b82200493cd`.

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
