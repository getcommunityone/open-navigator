---
pr: 3220
branch: feat/3217-openpublica-pass1
title: "feat(llm): Pass 1 transcribes OpenPublica meetings from their archive.org recording (#3217)"
author: jcbowyer
reviewed_at: 2026-12-11
reviewer: github-actions
head_sha: a83cdd6c5915f4d8338a99d1e6253710a5acec86
verdict: approve
---

# PR Review: feat(llm): Pass 1 transcribes OpenPublica meetings from their archive.org recording (#3217)

## Summary

Automated review (#648) for PR #3220 on `feat/3217-openpublica-pass1`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/contracts/meeting_reading.odcs.yaml`
- `dbt_project/models/marts/_schema_meeting_reading.yml`
- `dbt_project/models/marts/meeting_reading.sql`
- `packages/llm/src/llm/claude/tests/test_load_pass2.py`
- `packages/llm/src/llm/gemini/audio_extract.py`
- `packages/llm/src/llm/gemini/openpublica_audio.py`
- `packages/llm/src/llm/gemini/tests/fixtures/tone-3s.mp3`
- `packages/llm/src/llm/gemini/tests/test_openpublica_audio.py`
- `web_app/src/components/home/compareLayers.test.ts`
- `web_app/src/components/home/compareLayers.ts`
- `web_app/src/components/home/questionReads.test.ts`
- `web_app/src/components/home/questionReads.ts`
- `web_app/src/lib/meetingHref.test.ts`
- `web_app/src/lib/meetingHref.ts`
- `web_docs/docs/development/topic-sentiment-diarization-plan.md`

## CI Status

See the PR checks on `a83cdd6c5915`.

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
