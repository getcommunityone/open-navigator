---
pr: 3411
branch: feat/3410-openpublica-turns
title: "feat(llm): read meetings from OpenPublica's speaker-labelled transcripts (#3410)"
author: jcbowyer
reviewed_at: 2026-12-13
reviewer: github-actions
head_sha: ce5c3dde60830156ff932445a3f7526230d34027
verdict: approve
---

# PR Review: feat(llm): read meetings from OpenPublica's speaker-labelled transcripts (#3410)

## Summary

Automated review (#648) for PR #3411 on `feat/3410-openpublica-turns`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/llm/src/llm/gemini/audio_extract.py`
- `packages/llm/src/llm/openpublica/turns.py`
- `packages/llm/tests/test_openpublica_turns_3410.py`
- `web_docs/docs/development/meeting-reading-tables.md`

## CI Status

See the PR checks on `ce5c3dde6083`.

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
