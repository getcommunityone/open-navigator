---
pr: 3159
branch: fix/3050-topic-link-lag
title: "fix(dbt): served topic links keep up with keyword tags, with a test and a nightly step"
author: getcommunityone
reviewed_at: 2026-12-11
reviewer: coordinator
verdict: approve
---

# PR Review: served topic links keep up with keyword tags (#3050)

## Summary
Adds a singular dbt test that fails when a curated topic link tagged in `int_transcript_keyword_topic` is missing from `topic_transcript_link`, a nightly-crawl step that builds the tagger and link table in order, and a docs bullet. The cause (link table last built 2026-12-07, tagger re-scan 2026-12-08, nightly selector reaching neither model) is written in the issue. The test SQL matches both models' keys and passes on the local warehouse after the catch-up rebuild. Verdict: approve.

## Scope of Change
- Files changed: 3 (+48 / -0)
- Areas touched: dbt_project (test), agents (nightly-crawl command), web_docs
- Commits: 4637f6db7 fix(dbt): nightly build runs the topic tagger and served links, and a test fails when links lag
- Range reviewed: `origin/main...4637f6db7`

## CI Status
Pending at review time (Backend Tests, Frontend Build, Docs Build, API Types, PR conventions); re-read before merge.

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data: clean. The 897,514 / 3,679 figures in the docs and test header are real counts recorded in #3050.
- Personal data: clean.
- Destructive data changes: clean (a read-only test; the nightly step is an incremental build).

## Strengths
- Test joins on the same keys the model uses (`topic_id::text` vs `::integer`, `video_id`) and restricts to `civicsearch_topic.source = 'curated'`, matching the link model's `curated_topic` scope.
- Returns one row per topic with a count and example video, so a failure is actionable.
- Docs state the remaining hand-built counts honestly.

## Findings
### Blocking
None.
### Should fix
None.
### Nits
- The nightly step's runtime on a quiet night depends on the incremental path (#2510); the first run after a full tagger re-scan can take hours (7 h 19 min this time). The doc could say so; not blocking.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Closes #3050, branch `fix/3050-topic-link-lag`; issue has all four parts |
| Conventional Commits | Yes | |
| Docs with change | Yes | `incremental-nightly-build.md` updated |
| dbt for transformations | Yes | |
| No dim_/fact_ names | Yes | |

## Test Coverage
`dbt test --select assert_topic_transcript_link_covers_keyword_topic` run read-only locally: PASS (0 rows). Issue Done-when checked: test exists; cause written in issue comment; 9 distinct Alabama data-center video ids from the issue table are in `gold.topic_transcript_link` for topic 100001 (queried); nightly order builds the tagger before the link table.

## Verdict
approve
