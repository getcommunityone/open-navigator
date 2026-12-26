---
pr: 5424
branch: feat/2968-speaker-names-rescue
title: "feat(openpublica): name voices in speaker-numbered transcripts (code, model, tests)"
author: owner
reviewed_at: 2026-12-26
reviewer: antigravity
verdict: approve-with-nits
---

# PR Review: feat(openpublica): name voices in speaker-numbered transcripts (code, model, tests)

## Summary
Rescues the already-written, un-PR'd `feat/2968-openpublica-speaker-names` branch (`4f63fd180`) cleanly onto `origin/main` (`2464ddfbf`): code, private intermediate dbt model `int_openpublica_transcript__speaker_turn`, and 71 unit tests. No workflow, schedule, or paid LLM batch is added or started (`Refs #2968`).

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
None.

### 🔵 Nits / suggestions (Minor)
1. Live execution against the 20,462 speaker-numbered meetings remains separate and owner-approved on `#2968` (this PR ships code, model, and tests only).
2. `int_openpublica_transcript__speaker_turn` stores full `speaker_name` privately; any downstream served model must shorten non-officials to `"First L."` and never expose it directly (already documented in the model header).

## Verification
- `pytest -q packages/llm/tests/test_openpublica_speaker_names_2968.py`: `71 passed`.
- `ruff check packages/llm/src/llm/openpublica/speaker_names/ packages/llm/tests/test_openpublica_speaker_names_2968.py`: `All checks passed!`.
- `python -m models.odcs --check --dbt-dir "$PWD/dbt_project"`: `239 ODCS v3.1.0 contracts and their ODPS v1.0.0 data products are current and valid`.
- `dbt compile --select int_openpublica_transcript__speaker_turn`: exit 0.
- GitHub Actions checks pending at review commit time.

## Scans
- Secrets: clean.
- Privacy / personal data: explicit safeguards against naming students, youth commission participants, children introduced by parents, or matching street names as surnames; full names stay in private intermediate layer only.
- Paid compute / automation: clean (no workflows, schedules, or auto-triggered runs).

## Verdict
approve-with-nits.
