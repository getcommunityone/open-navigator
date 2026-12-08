---
pr: 2170
issue: 1135
branch: fix/1135-screen-first-person-status
title: "fix(topics): sensitive-topic tiles don't quote a speaker about their own status"
author: jcbowyer
reviewed_at: 2026-12-07
reviewer: coordinator (Claude Opus 5.5); the author of the change, so not an independent read
verdict: approve-with-nits
---

# PR Review: fix(topics): sensitive-topic tiles don't quote a speaker about their own status

## Summary

On five sensitive topics, `topic_transcript_link.evidence_passage` is now NULL when the quote, or the text around the
first keyword mention, has a first-person status phrase. The rule and the topic list are dbt macros, a dbt test guards
served data, and a db test runs the real model on Postgres. It is a privacy-protective change. Nothing blocks, but dbt
itself was not run here, and the rule is a word list with stated limits.

## Scope of Change

- Files changed: 6 (+179 / -2), plus this review file
- Areas touched: dbt_project (model, macros, test), tests, web_docs
- Range reviewed: merge base with `main` (61324da)..the code commit

## CI Status

Queued when this was written. Local: full suite 4608 passed, 93 skipped (main 4604 / 93); the new test files are
ruff-clean.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Personal data, privacy and data ethics: the change removes quotes that tie sensitive status to a resident (AGENTS.md
  "Sensitive data is never tied to a private person"). Test transcripts are synthetic.
- Secrets, fabricated data, destructive changes: clean. No rows are deleted; a column value becomes NULL.

## Strengths

- Columns, grain and primary key are unchanged; consumers already treat a NULL passage as "no quote".
- The context window answers a real failure the test exposed: `ts_headline` dropped "I'm" from the quote.
- The dbt test means a regression in the rule shows up in the warehouse build, not only in pytest.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

1. **dbt was not run.** The model was rendered with plain Jinja (with the macro file first) and executed on Postgres;
   `dbt parse/build` and the new dbt test were not. The macros use only plain Jinja, so they should compile, but the
   first warehouse build is the real check.
2. **Recall is limited.** A word rule misses status phrased without the first person or in unlisted words. The privacy
   page says so; hide/remove requests remain the backstop.
3. **The context window can drop policy quotes** when someone else's first-person status sentence is within 400
   characters of the first mention. Privacy-safe, but some tiles will lose a harmless quote.

### 🔵 Nits / suggestions (Minor)

1. Homeless encampments (100109) is added beyond the issue's example list; it covers the same people as 100018.
2. The #1915 test's render helper now prepends the macro file, as dbt would; its assertions are unchanged.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | `Closes #1135`; branch named for it |
| Conventional Commits | Yes | `fix(topics): ...` with the co-author trailer |
| dbt for transformations | Yes | The rule lives in dbt, not the API |
| Keys | Yes | PK and grain unchanged |
| Docs | Yes | `development/privacy-and-data-ethics.md` |
| Tests | Yes | db test failed before the fix; dbt singular test added |
| Privacy and data ethics | Yes | Removes sensitive self-disclosures from served quotes |

## Verdict

approve-with-nits. Nothing must change first; watch the first warehouse build.
