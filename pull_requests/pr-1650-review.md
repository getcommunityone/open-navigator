---
pr: 1650
issue: 1171
branch: fix/1171-city-scope-exact-match
title: "fix(stories): city scope matches the government's name exactly, not as a substring"
author: Claude Code agent
reviewed_at: 2026-12-03
reviewer: AI agent (self-review against .claude/review-rubric.md); this is a written review, not a GitHub approval
verdict: approve-with-nits
---

# PR Review: fix(stories): city scope matches the government's name exactly, not as a substring

## Summary
Reworked on 2026-12-03 after the owner's review note. #1651 (merged) already fixed the data-center routes with a
normalized whole-name match, so this PR no longer touches them. It moves that rule to `core_lib.text`
(`normalize_place_name`, `place_name_sql`; `data_centers.place_sql` now calls it) and applies it to the topic routes:
`topics.py`, `topic_timeline.py` (and so `topic_yoy.py`), `topic_companies.py`, `topic_caption_facts.py`. "Tuscaloosa"
no longer counts "Tuscaloosa County", and "City of Tuscaloosa" still matches. `exact_name_pattern` is gone.
No blocking finding.

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: none added. Fabricated data: none (test fixtures reuse existing place names). Personal data: none.
- Destructive data changes: none; read-only queries.

## Findings
- Decision: `recorded_coverage.py` is unchanged. Its docstring says the substring match is deliberate, so that
  "Tuscaloosa" also counts the Tuscaloosa City School District in the coverage count.
- Nit: not run against a database. The SQL is the expression #1651 already ships; here it is only checked as text.
  It wraps the column in functions, so a plain index on `jurisdiction_name` is not used for the city filter.
- Nit: other routes with the same `%city%` pattern (`meeting_browse`, `decision_browse`, `stats`, `search*`, `lenses`,
  `money_flow`, `policy_questions`) are outside the issue's list and unchanged.
- Tests: topic tests now expect the normalized bound value and no `ILIKE` on the place column; the helper has its own
  tests in `packages/core-lib/tests/test_city_scope.py`. None skipped or weakened.
- Docs: `web_docs/docs/guides/data-stories.md`, "How a city scope is matched (#1171)".

## Verification
`pytest tests packages/core-lib/tests`: 1789 passed, 78 skipped (this container, no database). CI runs the full suite.
