---
pr: 4013
issue: 1792
verdict: approve-with-nits
---

# PR #4013 review

Reviewed against `.claude/review-rubric.md`.

## Summary
Adds pickleball's outcome-axis known-answer passages (108), with the case rules the budget fixtures set in #3958, and
a test that pins the bars and cases. The free dry run finds no fixture problems and sends nothing. Verdict:
approve-with-nits.

## Scope of Change
`packages/llm/tests/fixtures/propositions/pickleball.yaml` (append only), `packages/llm/tests/test_validate_propositions.py`,
`web_docs/docs/development/jev-topic-positions-design.md` (section 3.13).

## CI Status
Read on the head commit before merge; all required checks must be green.

## Scans (secrets, fabricated data, personal data, destructive data changes)
Fixtures are test-only, fictional and say so in the file header; nothing reaches a served path. No paid call: the
dry run reports "Nothing sent". No data changes.

## Strengths
- Expected labels follow the tally or the action in each passage; sampled `conditional_support`,
  `amendment_request`, `public_for_officials_against`, `routine_update` and `both_sides` for `p2-operating-limits`
  and every case once for `p1-build-courts`: each label matches the passage.
- The per-item `alternative_site` case is read against the named site, as the registry note says.

## Findings
None blocking.

## Nits
- Passages are built from the budget templates, so speaker turns repeat across topics; enough for wording checks,
  but a later pass could vary the openings.
- One supporter's reason ("the courts are always full") reads more naturally for building courts than for limits.

## Repo-Rule Compliance
Branch `test/1792-pickleball-outcome-fixtures`, `Refs #1792`, Conventional Commits, design doc updated, no paid run
(owner's yes still required), no dbt change.

## Test Coverage
`pytest packages/llm/tests/test_validate_propositions.py packages/llm/tests/test_propositions.py`: 62 passed.

## Verdict
approve-with-nits
