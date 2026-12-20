---
pr: 4840
branch: fix/4810-santa-clara-ypsilanti
title: "fix(meetings): route LocalView Santa Clara and Ypsilanti Township meetings (#4810)"
author: jcbowyer
reviewed_at: 2026-12-20
reviewer: github-actions
head_sha: 0e89eb021168437111e1dcb7287c1445beb3794d
verdict: approve
---

# PR Review: fix(meetings): route LocalView Santa Clara and Ypsilanti Township meetings (#4810)

## Summary

Automated review (#648) for PR #4840 on `fix/4810-santa-clara-ypsilanti`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/models/intermediate/_intermediate.yml`
- `dbt_project/models/intermediate/int_recorded_meeting.sql`
- `dbt_project/seeds/source_place_correction.csv`
- `dbt_project/seeds/youtube_channel_attribution_override.csv`
- `dbt_project/tests/assert_recorded_meeting_santa_clara_ypsilanti_4810.sql`
- `web_docs/docs/development/youtube-channel-rules.md`

## CI Status

See the PR checks on `0e89eb021168`.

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
