---
pr: 3809
branch: feat/2102-homelessness-p6-relocate-out
title: "feat(llm): add homelessness p6, programs that send people out of town"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: python-packages-specialist subagent (read-only) and coordinator (cloud worker 7)
verdict: approve-with-nits
---

# PR Review: feat(llm): add homelessness p6, programs that send people out of town

## Summary

The PR adds `homelessness-and-shelters.p6-relocate-out` to the Jev proposition registry with the statement and boundary
note from #2102. It also adds 110 fictional known-answer passages in p4's case mix, a proposed red map direction for p6,
and the design-doc entry. P1 to P5 keep their `question_version`s, and Homeless encampments still reuses only P3 to P5.
The reviewer found one blocking defect, now fixed on the branch: `test_jev_no_public_questions_3043` pins a hash over
every proposition's version, and adding p6 changed it. The fix keeps that hash over the original 178 propositions, which
proves none moved, and pins p6 on its own. With that fix the whole `packages/llm` suite passes. Verdict:
approve-with-nits, once required CI is green.

## Scope of Change

- Files changed: 8 (+720 / -3, excluding this review file). Most of the additions are the fixture YAML.
- Areas touched: packages (llm), api (one table row), web_app (one table row), web_docs
- Commits:
  - 2f1f30d feat(llm): add homelessness p6, programs that send people out of town
  - 75493bb docs(pr-3809): auto-write rubric review [skip review]
  - 83ef2f1 fix(llm): keep the 178-proposition version pin, pin p6 on its own
- Range reviewed: `origin/main...83ef2f1`

## CI Status

| Check | Status |
|---|---|
| Frontend Build | pending on the new head (the first run was cancelled by the bot's push) |
| Documentation Build | pending |
| Backend Tests | pending |
| API Types | pending |
| PR conventions | pending |

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: clean.
- Fabricated data in a served path: clean. The only served-path changes are a colour direction row in
  `api/topic_readings.py` and `web_app/src/utils/propositionColor.ts`, and neither holds a number. The passages are
  test fixtures, never served.
- Personal data / privacy: clean. The passages use the same invented places and names as the existing fixtures, with no
  real people or brands. One passage mentioned a relative's housing status; it was reworded (nit 1, fixed).
- Destructive data changes: none. No dbt, no warehouse, nothing under `data/cache/`.

## Strengths

- p6 is appended after p5, so stored readings for p1 to p5 stay current. A new test pins their five versions.
- The reviewer caught a latent bug: the `[2:]` slice for Homeless encampments would have pulled P6 in as an encampments
  question. It is now `[2:5]`, and a test covers it.
- The fixtures match p4 case for case. The reviewer read every non-plain passage: roll calls agree with what members
  said, and wrong-topic and unrelated-sense passages don't touch P6.
- The paid steps (live validation, screen of past meetings) are left for the owner, and the free dry-run price is stated.

## Findings

### 🔴 Blocking (Critical)

None open. One was found and fixed on the branch:
`packages/llm/tests/test_jev_no_public_questions_3043.py:27`. The pin hashed every proposition's version, so
adding p6 failed it (`16c57baaa091368b` != `574adf88137f8da1`). Verified by running the test. Fixed in 83ef2f1: the
test now removes the slugs listed in `ADDED_SINCE_PIN`, asserts the remaining 178 still hash to the original pin, and
pins p6's own version.

### 🟡 Should fix (Important, non-blocking)

None open. One was found and fixed: `web_docs/docs/development/map-colour-rule.md` lists every homelessness direction,
and p6 was missing. Fixed in 83ef2f1 with a row marked "proposed, owner to confirm".

### 🔵 Nits / suggestions (Minor)

1. Fixed: the fixture passage `p6-relocate-out:reason_not_position:01` mentioned a relative's housing status; it is now
   a neutral reason.
2. Owner choice: the p6 map direction (red for "for") is marked proposed in both tables and in the doc until the owner
   confirms it.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | `feat/2102-...`, `Closes #2102`; the issue has all four parts |
| Conventional Commits | Yes | All three commits; agent trailers present |
| No fabricated data | Yes | Scan clean |
| New Python in `packages/` | Yes | Nothing in `scripts/` |
| dbt for transformations | N/A | No SQL |
| Naming / Keys / Calendar years | N/A | |
| Scope label / match evidence | N/A | No UI surface changed beyond one colour-table row |
| Docs | Yes | `jev-topic-positions-design.md` and `map-colour-rule.md` updated |
| Telemetry and logging | N/A | |
| Tests | Yes | New test for p1-p5 versions and the encampments slice; the version pin now covers additions explicitly |
| Shared libraries | Yes | `pytest packages/llm` 1595 passed, 4 skipped; the API topic tests passed |

## Test Coverage

Run locally in a CI-like venv (Python 3.11, `requirements.txt` plus the editable packages):

- `pytest packages/llm`: 1595 passed, 4 skipped.
- `pytest tests/test_api_topic_readings.py tests/test_api_topic_policy.py tests/test_api_topic_caption_facts.py`: passed,
  including the API/web direction-table parity test.
- `npx vitest run src/utils/propositionColor.test.ts src/components/stance`: 529 passed.
- `ruff check` on the changed Python: no new findings (the 36 already on `main` are unchanged).
- `python -m llm.typesafe.validate_propositions --topic homelessness-and-shelters --dry-run`: nothing sent, about $0.10.

Not run here: the paid Jev validation, and `screen_propositions --dry-run` (needs the warehouse).

## Verdict

**approve-with-nits.** Merge once Frontend Build, Documentation Build, Backend Tests and API Types are green on
83ef2f1 or later. The paid validation and screen of past meetings for p6 wait for the owner's yes.
