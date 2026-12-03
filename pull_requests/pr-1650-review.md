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
Every `ILIKE '%<city>%'` city filter on the data-center story endpoints, the topic endpoints, the timeline and recorded
coverage now binds the bare name (`core_lib.text.exact_name_pattern`), so `ILIKE` is a case-insensitive equality and
"Tuscaloosa" no longer counts "Tuscaloosa County". The helper escapes `%`, `_` and `\`. SQL text is unchanged, only the
bound parameter. No blocking finding.

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: none added. Fabricated data: none (test fixtures reuse existing place names). Personal data: none.
- Destructive data changes: none; read-only query parameters.

## Findings
- Nit: not run against a database. If a stored `jurisdiction_name` is "City of X" rather than "X", the city scope now
  finds nothing where a substring found it. The issue prefers `jurisdiction_id`; that follow-up is not in this PR.
- Nit: other routes with the same `%city%` pattern (`meeting_browse`, `decision_browse`, `stats`, `search*`, `lenses`,
  `money_flow`, `policy_questions`) are outside the issue's list and unchanged.
- Tests: a new timeline test and a helper test were written first and failed for the right reason. About 25 existing
  assertions were updated from `%City%` to `City` because the contract changed; none skipped or weakened.
- Docs: `web_docs/docs/guides/data-stories.md` gains "How a city scope is matched (#1171)".

## Verification
Full suite: 3761 passed, 79 skipped.
