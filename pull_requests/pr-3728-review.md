---
pr: 3728
branch: docs/1871-education-section-proposal
title: "docs(web_docs): propose a section of its own for school boards and education"
author: claude (cloud worker 3)
reviewed_at: 2026-12-15
reviewer: coordinator
verdict: approve
---

# PR Review: docs(web_docs): propose a section of its own for school boards and education

## Summary
Adds the written proposal #1871 asks for under `web_docs/docs/development/`: what an education section shows, three
ways the header could reach it (one recommended), the data it reads and the student privacy rules. It builds nothing
and changes no served path; the owner's pick stays open on the issue (`Refs #1871`). Verdict: approve.

## Scope of Change
- Files changed: 1 doc (+ this review)
- Areas touched: web_docs
- Commits: docs(web_docs): propose a section of its own for school boards and education
- Range reviewed: `origin/main..HEAD`

## CI Status
| Check | Status |
|---|---|
| Documentation Build | see the PR's checks on the head commit |

## Scans (secrets, fabricated data, personal data, destructive data changes)
Clean. The only figures (1,802 and 5,501 meetings) are the issue's own counts, labelled as plain sizes, not trends.

## Strengths
- Every data source named was checked to exist in the repository; the one missing piece (a district-to-town
  crosswalk) is named as new work, not assumed.
- The privacy section restates the binding rules (#2021, #3011, #3559, COPPA) and tightens them for a first build
  (no quotes).

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- Option A reopens the three-item header decision (#1880); the page says so, and the owner decides.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | `docs/1871-...`, `Refs #1871` |
| Conventional Commits | Yes | |
| Docs | Yes | kebab-case, frontmatter, under `web_docs/docs/development/` |
| No fabricated data | Yes | |
| Decisions written down | Yes | Decision section waits for the owner |

## Test Coverage
Doc only; the Documentation Build check covers it.

## Verdict
approve.
