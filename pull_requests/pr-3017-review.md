---
pr: 3017
branch: feat/2967-yt-speaker-name-window
title: "feat(speakers): catch more spoken names in YouTube captions (chair calls, hi I'm, next up)"
author: jcbowyer
reviewed_at: 2026-12-10
reviewer: github-actions
head_sha: d13aab3b978bdbec905aae9d5dffef65b13cc670
verdict: approve
---

# PR Review: feat(speakers): catch more spoken names in YouTube captions (chair calls, hi I'm, next up)

## Summary

Automated review (#648) for PR #3017 on `feat/2967-yt-speaker-name-window`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/models/intermediate/int_meeting_comment__turns.sql`
- `dbt_project/models/marts/_schema_meeting_speaker_intro.yml`
- `dbt_project/models/marts/meeting_passage_speaker.sql`
- `dbt_project/models/marts/meeting_speaker_intro.sql`
- `dbt_project/models/staging/_schema_stg_meeting_speaker_intro.yml`
- `dbt_project/models/staging/_staging.yml`
- `packages/ingestion/src/ingestion/youtube/speaker_intros.py`
- `packages/ingestion/tests/test_speaker_intros.py`

## CI Status

See the PR checks on `d13aab3b978b`.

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
