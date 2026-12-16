---
pr: 4153
branch: test/1792-lpr-outcome-fixtures
title: "test(llm): outcome-axis known-answer fixtures for the license plate readers topic"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: coordinator (cloud worker 1)
verdict: approve
---

# PR Review: test(llm): outcome-axis known-answer fixtures for the license plate readers topic

## Summary
Adds 159 written outcome-axis passages for license plate readers (53 per proposition, 31 directional and 22
negatives), covering every section 3.1 case, for `p1-procure`, `p2-limits` and `p3-remove`, plus a test that pins
the bars, the cases, the wrong-topic labels and the removal rule, and a "License plate readers" paragraph in the design
doc. `p3-remove` reads a passed removal as `repealed_or_removed`, never `adopted`. The free dry run finds no fixture
problems and sends nothing; no paid call is made. Verdict: approve.

## Scope of Change
- Files changed: 3 (fixtures YAML, one test, one doc) plus this review; test and docs only
- Areas touched: packages/llm (tests), web_docs
- Commits: d7f8012ea test(llm): outcome-axis known-answer fixtures for the license plate readers topic; 9ab07e0b5 docs(pr-4153): auto-write rubric review (replaced by this file)
- Range reviewed: `b620ff960..d7f8012ea`

## CI Status
| Check | Status |
|---|---|
| Backend Tests | pending at review time; `pytest packages/llm/tests/test_validate_propositions.py packages/llm/tests/test_propositions.py` passed locally (65 passed) |
| Frontend Build, Documentation Build, API Types | pending at review time |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean (no key, token or password patterns in added lines).
- Fabricated data in a served path: clean. The passages are fictional test fixtures under `packages/llm/tests/`, never served.
- Personal data: clean. Fictional bodies and surnames only; residents are "Resident", no minors.
- Destructive data changes: none.

## Strengths
- Same 53-case shape as bike lanes, pickleball and fluoridation, so the topics are scored alike.
- The removal split matches bike lanes' `p2-remove-lane`, and the test fails if another topic's wording leaks in.
- The wrong-topic set uses real near misses for the topic's words (an e-reader kiosk, a dog license form).

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- The passages were reworded from fluoridation's by a one-off script, so sentence shapes repeat across topics. That
  is the point of a shared case set, but a paraphrase check run would benefit from more varied wording later.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Pass | `test/1792-...`, `Refs #1792` (the issue stays open: 10 topics and the paid run remain) |
| Conventional Commits | Pass | co-author trailer present |
| No fabricated data | Pass | fixtures only, in tests |
| New Python in `packages/` | Pass | no new library code |
| Docs | Pass | `jev-topic-positions-design.md`, "License plate readers" |
| Tests | Pass | new test pins the fixtures |
| Paid compute | Pass | dry run only; the real run waits for the owner |
