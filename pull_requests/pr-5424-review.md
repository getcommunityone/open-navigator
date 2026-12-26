---
pr: 5424
branch: feat/2968-speaker-names-rescue
title: "feat(openpublica): name voices in speaker-numbered transcripts (code, model, tests)"
author: jcbowyer
reviewed_at: 2026-12-26
reviewer: github-actions
head_sha: be61a431906d3ec9374b85c417e97a448c90fc33
verdict: approve
---

# PR Review: feat(openpublica): name voices in speaker-numbered transcripts (code, model, tests)

## Summary

Automated review (#648) for PR #5424 on `feat/2968-speaker-names-rescue`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/models/intermediate/_schema_int_openpublica_speaker.yml`
- `dbt_project/models/intermediate/int_openpublica_transcript__speaker_turn.sql`
- `dbt_project/models/staging/_staging.yml`
- `packages/llm/src/llm/openpublica/speaker_names/__init__.py`
- `packages/llm/src/llm/openpublica/speaker_names/checks.py`
- `packages/llm/src/llm/openpublica/speaker_names/choose.py`
- `packages/llm/src/llm/openpublica/speaker_names/clues.py`
- `packages/llm/src/llm/openpublica/speaker_names/people.py`
- `packages/llm/src/llm/openpublica/speaker_names/prompt.py`
- `packages/llm/src/llm/openpublica/speaker_names/rules.py`
- `packages/llm/src/llm/openpublica/speaker_names/run.py`
- `packages/llm/tests/test_openpublica_speaker_names_2968.py`

## CI Status

See the PR checks on `be61a431906d`.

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
