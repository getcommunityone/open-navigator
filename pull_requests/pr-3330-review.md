---
pr: 3330
branch: fix/3008-other-state-recordings
title: "fix(youtube): file other states' county channels under their real county, and test for it (#3008)"
author: jcbowyer
reviewed_at: 2026-12-12
reviewer: github-actions
head_sha: 4f95e9c70cdfcece4f69e57f0a44536cd3262f18
verdict: approve
---

# PR Review: fix(youtube): file other states' county channels under their real county, and test for it (#3008)

## Summary

Automated review (#648) for PR #3330 on `fix/3008-other-state-recordings`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/models/marts/_schema_data_center_meeting_mention.yml`
- `dbt_project/models/marts/_schema_data_center_meeting_position.yml`
- `dbt_project/seeds/youtube_channel_attribution_override.csv`
- `dbt_project/tests/assert_recording_not_named_for_another_state.sql`
- `web_docs/docs/data-sources/youtube-discovery.md`

## CI Status

See the PR checks on `4f95e9c70cdf`.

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
