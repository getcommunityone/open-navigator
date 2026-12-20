---
pr: 4902
branch: feat/4892-openpublica-speaker-names
title: "feat(openpublica): name Open Publica speaker numbers from introductions, chair calls and roll call"
author: jcbowyer
reviewed_at: 2026-12-20
reviewer: github-actions
head_sha: d68535fe1be8aac7000e8f19b4f62fe6f80ea842
verdict: approve
---

# PR Review: feat(openpublica): name Open Publica speaker numbers from introductions, chair calls and roll call

## Summary

Automated review (#648) for PR #4902 on `feat/4892-openpublica-speaker-names`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/batch_jobs.py`
- `packages/ingestion/src/ingestion/openpublica/speaker_names.py`
- `packages/ingestion/systemd/openpublica-nightly.service`
- `packages/ingestion/tests/test_openpublica_speaker_names_4892.py`
- `packages/llm/src/llm/openpublica/turns.py`
- `packages/llm/tests/test_openpublica_turns_derived_names_4892.py`
- `packages/scrapers/scripts/youtube_run_priority_states_last_n.sh`
- `tests/test_batch_job_stage_controls_761.py`
- `tests/test_speaker_names_step_4892.py`
- `web_docs/docs/data-sources/openpublica.md`
- `web_docs/docs/development/speaker-names-from-self-introductions.md`

## CI Status

See the PR checks on `d68535fe1be8`.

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
