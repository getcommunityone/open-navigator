---
pr: 4680
branch: feat/3064-op-role-media
title: "feat(speakers): expose archive.org audio_url, county official match, and civic title roles (#3064)"
author: jcbowyer
reviewed_at: 2026-12-19
reviewer: github-actions
head_sha: 9b22c4ef9d83c210f8332b3b627fc763e1cf4bb9
verdict: approve
---

# PR Review: feat(speakers): expose archive.org audio_url, county official match, and civic title roles (#3064)

## Summary

Automated review (#648) for PR #4680 on `feat/3064-op-role-media`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/data_centers.py`
- `api/routes/topics.py`
- `dbt_project/models/marts/_schema_meeting_speaker_intro.yml`
- `dbt_project/models/marts/meeting_speaker_intro.sql`
- `tests/test_api_data_center_meeting_mentions.py`
- `tests/test_api_passage_speakers.py`
- `web_app/src/lib/api.types.ts`
- `web_docs/docs/development/speaker-names-from-self-introductions.md`

## CI Status

See the PR checks on `9b22c4ef9d83`.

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
