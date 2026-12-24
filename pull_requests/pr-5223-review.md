---
pr: 5223
branch: fix/3010-two-channel-copies
title: "fix(meetings): count a meeting on two YouTube channels once"
author: jcbowyer
reviewed_at: 2026-12-24
reviewer: github-actions
head_sha: 10559945f9b5be3f2c7debfe40c41ba49fdc4887
verdict: approve
---

# PR Review: fix(meetings): count a meeting on two YouTube channels once

## Summary

Automated review (#648) for PR #5223 on `fix/3010-two-channel-copies`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/contracts/meeting_source_map.odcs.yaml`
- `dbt_project/models/intermediate/_schema_int_meeting_copy.yml`
- `dbt_project/models/intermediate/int_meeting_copy__youtube.sql`
- `dbt_project/models/intermediate/int_meeting_copy__youtube_overlap.sql`
- `dbt_project/models/intermediate/int_youtube_transcript_fingerprint.sql`
- `dbt_project/models/marts/_schema_meeting_source_map.yml`
- `dbt_project/models/marts/meeting_source_map.sql`
- `dbt_project/tests/assert_youtube_copies_counted_once_3010.sql`
- `packages/hosting/src/hosting/topic_nightly.py`
- `packages/hosting/tests/test_topic_nightly_4582.py`
- `web_docs/docs/development/trend-measures.md`

## CI Status

See the PR checks on `10559945f9b5`.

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
