---
pr: 4047
branch: perf/1364-topic-passage
title: "perf(dbt): precomputed topic_passage windows for nonprofits named in a topic meeting"
author: cloud worker 3 (Claude Code)
reviewed_at: 2026-12-16
reviewer: cloud worker 3 (coordinator)
verdict: approve-with-nits
---

# PR Review: perf(dbt): precomputed topic_passage windows for nonprofits named in a topic meeting

## Summary
Adds the incremental gold model `topic_passage`: about 250-character windows around every topic phrase hit (at most
100 per topic and meeting), cut in one regex split and match pass per transcript. It also points
`int_topic_organization__named_in_meeting` at these windows plus the old evidence passage, with the precision rules
unchanged. `dbt parse` and `dbt compile` pass, and the window SQL gave the expected passages on a fake transcript.
The build time can only be measured on the warehouse. Held for the owner's dbt rebuild.

## Scope of Change
- Files changed: 6 (model, schema.yml, sync macro, int model, topic-organizations.md, this review)
- Areas touched: dbt_project, web_docs
- Range reviewed: `origin/main..perf/1364-topic-passage`

## CI Status
| Check | Status |
|---|---|
| Required checks | read on the head commit; merge held (`hold: dbt rebuild`) |

## Scans (secrets, fabricated data, personal data, destructive data changes)
Clean. Passages are copied from public meeting transcripts already in gold; the table is not published to `public`.
The post-hook deletes only `topic_passage` rows whose link left `topic_transcript_link`. No counts are invented in the
doc.

## Strengths
- The phrase regex is the one `topic_transcript_link` builds, so a window exists exactly where the link found the topic.
- Downstream models were listed with `dbt ls`, and the int model's output columns are unchanged.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- A re-fetched transcript or an edited keyword list needs `--full-refresh`, as the doc says. A note in the nightly
  runbook would help the owner remember.
- The first full build cuts every linked transcript once. The under-five-minute goal applies to the nightly run, and the
  first build may take longer.

## Repo-Rule Compliance
| Rule | Status |
|---|---|
| dbt for transforms, no dim_/fact_ | ✅ |
| PK and FK constraints | ✅ |
| state_code and state | ✅ |
| Downstream checked via the DAG | ✅ |
| Docs with the change | ✅ topic-organizations.md |

## Test Coverage
Schema tests: unique and not_null PK, relationships to `civicsearch_topic`. Window logic was checked by hand on a fake
transcript in a throwaway Postgres.

## Verdict
approve-with-nits (held: `hold: dbt rebuild`)
