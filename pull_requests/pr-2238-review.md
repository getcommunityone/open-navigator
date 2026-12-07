---
pr: 2238
branch: docs/2236-openpublica-vs-our-analysis
title: "docs(openpublica): compare Open Publica summaries with our light analysis on shared meetings"
author: jcbowyer
reviewed_at: 2026-12-07
reviewer: data-dbt-specialist subagent (read-only) and coordinator
verdict: approve
---

# PR Review: docs(openpublica): compare Open Publica summaries with our light analysis on shared meetings

## Summary
The PR adds a free comparison of Open Publica's summaries with our light analysis on the 78 meetings both have, as
a development doc. The SQL is kept as a dbt analysis, which is not materialized, so nothing is published. A
reviewer recomputed every number in the doc from the SQL against the local warehouse, and all of them match. The
joins don't fan out, and the doc repeats no resident names or addresses. Verdict: approve.

## Scope of Change
- Files changed: 3 (+184 / -0), plus the CI bot's review file, replaced by this one
- Areas touched: web_docs, dbt_project (analyses only)
- Commits:
  - 98d6cfe1 docs(openpublica): compare Open Publica summaries with our light analysis on shared meetings
  - 478ab04c docs(pr-2238): auto-write rubric review [skip review]
- Range reviewed: `c110c627..478ab04c`

## CI Status
| Check | Status |
|---|---|
| PR conventions | pass |
| Write pull_requests/pr-N-review.md | pass |
| Documentation Build | pending at review time |
| Backend Tests | pending at review time |
| Frontend Build | pending at review time |
| API Types | pending at review time |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data in a served path: clean. No `api/` or `web_app/src/` change, and every figure in the doc was
  recomputed from the warehouse.
- Personal data and privacy: clean. Open Publica's summaries name residents who spoke, with their home addresses.
  The doc names none of them, and it says that the site's privacy filter masks them.
- Destructive or bulky data changes: clean. The dbt analysis is SELECT only and is never materialized.

## Strengths
- The comparison is reproducible: one SQL file holds every number, with the steps to rerun it.
- The doc is careful about what the counts mean: they show how much each side reports, not which side is right.
- The paid next steps are marked as waiting for a cost estimate and the owner's yes.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
None.

### 🔵 Nits / suggestions (Minor)
None. The reviewer raised two points, and both were verified by the coordinator, so they are not findings:
- **Worked example.** The coordinator read Open Publica's summary and our four `event_decision` rows for meeting 4310
  directly, and they match the doc.
- **"All 78 transcripts are downloaded".** Every one of the 78 has `status = 'ok'` (63 + 15).

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | #2236 has all four parts; the branch name and `Closes #2236` are correct |
| Conventional Commits | Yes | Co-author trailer present |
| No fabricated data | Yes | Numbers recomputed |
| New Python in `packages/` | n/a | No Python |
| dbt for transformations | Yes | The comparison SQL lives in `dbt_project/analyses/` |
| Naming | n/a | No new model |
| Keys | n/a | Nothing served in `public` |
| Calendar years | n/a | |
| Scope label / match evidence | n/a | No UI |
| Docs | Yes | Under `web_docs/docs/development/`, kebab-case, frontmatter; the source page links to it |
| Telemetry and logging | n/a | |
| Tests | n/a | Docs and a non-materialized analysis; verified by rerunning the SQL |
| Shared libraries | n/a | |

## Test Coverage
- No behaviour change, so there are no tests.
- The analysis SQL was run against the local warehouse with its refs replaced by the real tables (78 rows). The
  reviewer checked that `analysis_id` and `meeting_id` are unique, so the joins can't duplicate rows.
- `dbt compile` was not run locally, because it republishes local public views.
- The Docusaurus build is left to CI.

## Verdict
Approve, and merge once the required checks are green.
