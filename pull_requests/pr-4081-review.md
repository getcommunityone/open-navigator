---
pr: 4081
branch: fix/1281-hide-passage-speakers
title: "fix(api): clear a passage speaker's name when they ask to hide it"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: github-actions
head_sha: dc12547c099284350e275704bc4feacad8f752cc
verdict: approve
---

# PR Review: fix(api): clear a passage speaker's name when they ask to hide it

## Summary

Automated review (#648) for PR #4081 on `fix/1281-hide-passage-speakers`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/models.py`
- `api/routes/data_centers.py`
- `api/routes/speaker_claims.py`
- `api/routes/topics.py`
- `api/speaker_hide.py`
- `packages/hosting/scripts/neon/migrations/125_speaker_claim_passage_speaker.sql`
- `tests/test_api_passage_speakers.py`
- `tests/test_api_speaker_claims.py`
- `web_docs/docs/development/people-claim-and-privacy.md`
- `web_docs/docs/development/speaker-names-from-self-introductions.md`

## CI Status

See the PR checks on `dc12547c0992`.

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
