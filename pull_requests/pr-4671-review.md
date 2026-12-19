---
pr: 4671
branch: feat/3064-openpublica-speaker-intros
title: "feat(speakers): link Open Publica data-center quotes to YouTube and keep speaker roles"
author: jcbowyer
reviewed_at: 2026-12-19
reviewer: github-actions
head_sha: 6bf543442225a8f2ded57efcd6dbb66eab2655ab
verdict: approve
---

# PR Review: feat(speakers): link Open Publica data-center quotes to YouTube and keep speaker roles

## Summary

Automated review (#648) for PR #4671 on `feat/3064-openpublica-speaker-intros`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/data_centers.py`
- `api/routes/topics.py`
- `packages/ingestion/src/ingestion/youtube/speaker_intros.py`
- `packages/ingestion/tests/test_speaker_intros.py`
- `tests/test_api_data_center_meeting_mentions.py`
- `web_docs/docs/development/speaker-names-from-self-introductions.md`

## CI Status

See the PR checks on `6bf543442225`.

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
