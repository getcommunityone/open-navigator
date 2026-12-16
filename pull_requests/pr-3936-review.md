---
pr: 3936
branch: docs/2218-seo-hub-decision
title: "docs(seo): decision page for topic hubs versus committee pages"
author: jcbowyer (cloud worker 5)
reviewed_at: 2026-12-16
reviewer: coordinator
verdict: approve
---

# PR Review: docs(seo): decision page for topic hubs versus committee pages

## Summary
First slice of #2218: the decision page the issue's first "Done when" line asks for. It describes what already ships
(checked against `api/seo.py` and `api/seo_detail.py`), compares the two options, sets thin-content rules and gives a
build contract. It recommends body pages as the hub with a 3-meeting minimum, for the owner to confirm. Docs only.
Approve.

## Scope of Change
- Files changed: 1 new doc (+~110) plus this review
- Areas touched: web_docs
- Commits: docs(seo): decision page for topic hubs versus committee pages
- Range reviewed: `origin/main..docs/2218-seo-hub-decision`

## CI Status
| Check | Status |
|---|---|
| Documentation Build | read on the head commit before merge |

## Scans (secrets, fabricated data, personal data, destructive data changes)
All clean. The page quotes no warehouse counts; the only numbers are code constants (8 list items, 25 meetings per
state) and the proposed minimum (3), labelled as a proposal.

## Strengths
- Facts about current behaviour were checked in code (the `bodies` sitemap query, `body_meta`, the story thin rule).
- The build contract names the setting, the join path (the one `DECISION_SQL` already uses) and the tests.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
None.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | `docs/2218-…`, `Refs #2218` |
| Conventional Commits | ✅ | |
| No fabricated data | ✅ | no counts invented |
| Docs | ✅ | `web_docs/docs/development/`, kebab-case, frontmatter |
| Decisions written down | ✅ | the page is the decision record |

## Test Coverage
Docs only; the Documentation Build check covers it.

## Verdict
approve. Merge once the required checks are green.
