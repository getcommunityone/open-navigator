---
pr: 5425
branch: feat/4321-meeting-references-rescue
title: "feat(llm): identify organizations and leaders mentioned in meetings (code, model, tests)"
author: owner
reviewed_at: 2026-12-26
reviewer: antigravity
verdict: approve-with-nits
---

# PR Review: feat(llm): identify organizations and leaders mentioned in meetings (code, model, tests)

## Summary
Rescues the already-written, un-PR'd `feat/4321-meeting-references` branch (`1855d979b`) cleanly onto `origin/main` (`2464ddfbf`): code, intermediate dbt model `int_meeting_reference__organization`, and 79 unit tests (plus a 1-line import-sort fix in `test_meeting_references_4321.py`). No workflow, schedule, or paid LLM batch is added or started (`Refs #4321`).

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
None.

### 🔵 Nits / suggestions (Minor)
1. Live execution against the 9,969 launch-topic meetings remains separate and owner-approved on `#4321`.
2. `int_meeting_reference__organization` links to `mdm_organization` only on unique exact matches (`n_organizations = 1`); ambiguous names intentionally stay unlinked.

## Verification
- `pytest -q packages/llm/tests/test_meeting_references_4321.py`: `79 passed`.
- `ruff check packages/llm/src/llm/mentions/referenced/ packages/llm/tests/test_meeting_references_4321.py`: `All checks passed!`.
- `python -m models.odcs --check --dbt-dir "$PWD/dbt_project"`: `239 ODCS v3.1.0 contracts and their ODPS v1.0.0 data products are current and valid`.
- `dbt compile --select int_meeting_reference__organization`: exit 0.
- GitHub Actions checks pending at review commit time.

## Scans
- Secrets: clean.
- Privacy / nonprofit neutrality: refuses naming leaders of places of worship, clergy, people/bills/streets/prayers as organizations, and public staff/pairs as business leaders; politicians checked against state lists.
- Paid compute / automation: clean (no workflows, schedules, or auto-triggered runs).

## Verdict
approve-with-nits.
