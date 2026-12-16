---
pr: 3907
branch: docs/2754-community-site-eligibility
title: "docs(web_docs): hosted community sites: owner go and eligibility rule"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: coordinator (cloud session), refining the github-actions heuristic review
head_sha: 8c7935dbbfe3a966d8e7dd908103fbbc63a7e4db
verdict: approve-with-nits
---

# PR Review: docs(web_docs): hosted community sites: owner go and eligibility rule

## Summary
A docs-only change to `web_docs/docs/development/hosted-community-websites-design.md`. It records the owner's go of
2026-12-16 and states the eligibility rule in terms of real `public.jurisdictions` columns. I checked each claim against
`dbt_project/models/marts/jurisdictions.sql`, `_schema_jurisdictions.yml` and `int_jurisdictions.sql`, and they hold.
The page also fixes the old candidate list, which would have let in school districts and census county divisions.
Verdict: approve-with-nits.

## Scope of Change
- Files changed: 1 (docs), plus this review file
- Areas touched: web_docs
- Commits: 8c7935d docs(web_docs): record the owner's go and the hosted community site eligibility rule
- Range reviewed: `477903b..8c7935d`

## CI Status
| Check | Status |
|---|---|
| Frontend Build | success |
| Documentation Build | success |
| Backend Tests | success |
| API Types | success |
| PR conventions | success |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data: clean. No counts appear; the page keeps the rule that counts wait for #2577.
- Personal data: clean.
- Destructive data changes: none.

## Strengths
- The rule names the allowed categories instead of excluding the others, so a special district added to the table later still can't match.
- The page states one known limit (FUNCSTAT and LSAD aren't in the mart) and doesn't hide it.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
1. `hosted-community-websites-design.md`, Eligibility rule: the page names `api/routes/community_sites.py`, which comes in the next PR on #2754. Until that merges, the path doesn't exist yet. Accepted, because the next PR lands it.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | `Refs #2754` (the issue stays open for the page and follow-ups); branch `docs/2754-…` |
| Conventional Commits | Yes | Co-author trailer present |
| No fabricated data | Yes | No figures |
| Docs | Yes | Under `web_docs/docs/development/`, kebab-case, frontmatter kept |
| Others (dbt, API, UI) | n/a | Docs only |

## Test Coverage
Docs only. Documentation Build passed in CI.

## Verdict
approve-with-nits: ready to merge.
