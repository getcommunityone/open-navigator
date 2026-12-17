---
pr: 4401
branch: feat/4212-place-nicknames
title: "feat(places): a town's approved Wikidata nickname, "Around [nickname]" under its name (#4212)"
author: jcbowyer
reviewed_at: 2026-12-17
reviewer: coordinator
head_sha: 939f6f4414aafd980eff90255dbee0e28cc5a70d
verdict: approve-with-nits
---

# PR Review: feat(places): a town's approved Wikidata nickname, "Around [nickname]" under its name (#4212)

## Summary
Adds a Wikidata nickname loader, a staging view, an approval seed and the `place_nickname` mart, the `nickname` field on `GET /api/places/lookup`, and an "Around [nickname]" line in the town masthead.

## Scans
- Secrets: none in the diff.
- Fabricated data: none. Every nickname comes from Wikidata and links to its item. The approval seed is empty, so the served mart has no rows; tests use fixtures only.
- Personal data: none. Nicknames describe places.
- Destructive data changes: none. The loader only creates and upserts its own two bronze tables; a test checks it runs nothing else.

## Findings
- 🟢 Nit: Wikidata's query service answered 429 after one query in this run. The loader stops as it should, and the next run skips the 200 places already answered.
- 🟢 Nit: the weekly email doesn't show the nickname yet; filed as #4399.

## Test Coverage
- Loader: the Census code rule, which places are asked, the query text (English, not deprecated, item ids only, batch limit), parsing (trim, de-duplicate, skip bad ids), batching with the delay, stopping on a 429 with no wait, and that saving runs only the table set-up and the two upserts.
- API: the lookup carries an approved nickname and its source, and nulls without one.
- Front end: the masthead shows "Around" with the link, and nothing without a nickname.
- dbt: unique and not-null place, FK to `jurisdictions`, not-null source link; seed column tests.

## Scope of Change

- 26 files changed, 897 insertions(+), 5 deletions(-)
- Areas touched: api, dbt_project, packages, tests, web_app, web_docs
- Range reviewed: `origin/main...939f6f441`

## CI Status

The required checks must be green on the final commit before merge.

## Verdict

approve-with-nits. Merge when the required checks are green.
