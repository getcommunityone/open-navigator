---
pr: 4418
branch: feat/4415-newsletter-search
title: "feat(search): find past Our Town Weekly editions by their words (#4415)"
author: jcbowyer
reviewed_at: 2026-12-17
reviewer: coordinator
head_sha: 0723a1b8b0ddd3d1e7acd13a3dd21e7348d7fdce
verdict: approve-with-nits
---

# PR Review: feat(search): find past Our Town Weekly editions by their words (#4415)

## Summary
Adds past Our Town Weekly editions as a search type, with a text index on the edition lines, the search page tab and docs.

## Scans
- Secrets: none.
- Fabricated data: none. Every result is a real edition; the count is a real count with no cap. Test rows stay in tests.
- Personal data: none new. Edition lines are already served on `/this-week`; search only finds them.
- Destructive data changes: none. One index was added (built concurrently); nothing removed.

## Findings
- 🟢 Nit: a broad word nationwide ("zoning") takes about 2.8 s with its count, inside the 10 s leg limit and in parallel with the other types.
- 🟢 Nit: some lines are titled just "Summary", so their snippet starts with that word.

## Test Coverage
- SQL: the query's text matches the index expression in the dbt model; each line once in its own place's edition; grouping, order and `<mark>`; state and city scope; no-words browse; uncapped count; dates on every leg (in the #4268 tests).
- Result shape and link; a later page asks for enough rows; a failing leg is no results.
- Route: `types=newsletters` returns the results and `type_totals.newsletters`.

## Scope of Change

- 12 files changed, 484 insertions(+), 15 deletions(-)
- Areas touched: api, dbt_project, tests, web_app, web_docs
- Range reviewed: `origin/main...0723a1b8b`

## CI Status

The required checks must be green on the final commit before merge.

## Verdict

approve-with-nits. Merge when the required checks are green.
