---
pr: 4096
branch: test/1792-fluoridation-outcome-fixtures
title: "test(llm): outcome-axis known-answer fixtures for the water fluoridation topic"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: coordinator (cloud worker 1)
verdict: approve
---

# PR Review: test(llm): outcome-axis known-answer fixtures for the water fluoridation topic

## Summary
Adds 106 written outcome-axis passages for water fluoridation (53 per proposition, 31 directional and 22 negatives),
covering every section 3.1 case, plus a test that pins the bars, the cases and the labels, and a §3.13 paragraph in the
design doc. `p2-refer-to-voters` reads a passed referral as `placed_on_ballot`, never `adopted`. The free dry run
finds no fixture problems and sends nothing; no paid call is made. Verdict: approve.

## Scope of Change
- Files changed: 3 (fixtures YAML, one test, one doc), test and docs only
- Areas touched: packages (tests), web_docs
- Commits: 22d4aa79b test(llm): outcome-axis known-answer fixtures for the water fluoridation topic; 764330336 docs(pr-4096): auto-write rubric review (replaced by this file)
- Range reviewed: `d55aef871..22d4aa79b`

## CI Status
| Check | Status |
|---|---|
| Backend Tests | pending at review time; `pytest packages/llm/tests` passed locally (1126 passed, 3 skipped) |
| Frontend Build, Documentation Build, API Types | pending at review time |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean (no key, token or password patterns in added lines).
- Fabricated data in a served path: clean. The passages are fictional test fixtures under `packages/llm/tests/`, never served.
- Personal data: clean. Fictional bodies and surnames only, no real people, no residents named (speakers are "Resident").
- Destructive data changes: none.

## Strengths
- Same 53-case shape as bike lanes and pickleball, so the four topics are scored alike.
- The referral rule is pinned: `placed_on_ballot` present, `adopted`/`adopted_with_changes` absent.
- The wrong-topic set includes a ballot question on another subject, a realistic near miss for the referral proposition.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- `packages/llm/tests/test_validate_propositions.py`: the file as a whole is not `ruff format` clean (it wasn't before
  this PR either); the new test follows the file's existing style. Not worth a separate change.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Pass | `test/1792-...`, `Refs #1792` (the issue stays open: 11 topics and the paid run remain) |
| Conventional Commits | Pass | co-author trailer present |
| No fabricated data | Pass | fixtures only, in tests |
| New Python in `packages/` | Pass | no new code |
| Docs | Pass | `jev-topic-positions-design.md` §3.13 |
| Tests | Pass | new test pins the fixtures |
| Shared libraries | Pass | `packages/llm` tests run |
| dbt, Naming, Keys, Calendar years, Scope label, Match evidence, Telemetry | n/a | not touched |

## Test Coverage
`test_water_fluoridation_outcome_fixtures_meet_the_bars_and_cover_every_case` checks `check_fixtures`, the 25/20 bars,
every required case, the wrong-topic labels and the referral rule. Ran `pytest packages/llm/tests` (1126 passed) and
`python -m llm.typesafe.validate_propositions --topic water-fluoridation --dry-run` ("Nothing sent.").

## Verdict
approve
