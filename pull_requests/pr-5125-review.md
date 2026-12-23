---
pr: 5125
branch: fix/3329-reviewed-false-alarms
title: "fix(youtube): move four channels to the right state and check every state for wrong filings"
author: jcbowyer
reviewed_at: 2026-12-23
reviewer: github-actions
head_sha: 91abc4abd25d4241f944e628179291ad9371c222
verdict: approve
---

# PR Review: fix(youtube): move four channels to the right state and check every state for wrong filings

## Summary

Automated review (#648) for PR #5125 on `fix/3329-reviewed-false-alarms`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/macros/recordings_naming_another_state.sql`
- `dbt_project/seeds/_schema_reviewed_other_state_mention.yml`
- `dbt_project/seeds/reviewed_other_state_mention.csv`
- `dbt_project/seeds/youtube_channel_attribution_override.csv`
- `dbt_project/tests/assert_recording_not_named_for_another_state.sql`
- `dbt_project/tests/assert_recording_not_named_for_another_state_elsewhere.sql`
- `web_docs/docs/data-sources/youtube-discovery.md`

## CI Status

See the PR checks on `91abc4abd25d`.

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
