---
pr: 5032
branch: fix/2228-str-alliance-meeting-counts
title: "fix(dbt): count STR alliance meetings missing a video jurisdiction"
author: jcbowyer
reviewed_at: 2026-12-20
reviewer: coordinator
verdict: approve-with-nits
---

# PR Review: fix(dbt): count STR alliance meetings missing a video jurisdiction

## Summary
`gold.str_alliance` now counts short-term-rental meetings from transcript links, including OpenPublica meetings and YouTube links with no `meeting_video_jurisdiction` row. After a guarded rebuild, Dallas, San Diego and Virginia Beach match the transcript-link counts. Verdict: approve-with-nits.

## Scope of Change
- Files changed: 4 (+113 / -12)
- Areas touched: dbt_project / web_docs
- Commits: 5bd672f09 fix(dbt): count STR alliance meetings missing a video jurisdiction
- Range reviewed: `923fd6a8a..5bd672f09`

## CI Status
| Check | Status |
|---|---|
| Frontend Build | pending at review time |
| Documentation Build | pending at review time |
| Backend Tests | pending at review time |
| API Types | pending at review time |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean
- Fabricated data: clean. Counts come from warehouse tables.
- Personal data: clean
- Destructive data changes: clean. Table rebuild of `gold.str_alliance` only.

## Strengths
- Fixes the join that dropped OpenPublica meetings.
- Regression test uses live transcript-link counts, not hard-coded expected totals.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
None.

### 🔵 Nits / suggestions (Minor)
- Dallas city currently has 3 STR transcript links. The 130 YouTube videos named in the issue are no longer filed under `dallas_4819000`.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | yes | Closes #2228 |
| dbt for transformations | yes | |
| Docs | yes | |
| Tests | yes | |

## Test Coverage
Local: guarded `dbt run --select str_alliance`, dbt test for the three cities, docs build.

## Verdict
approve-with-nits. Merge when required CI is green.
