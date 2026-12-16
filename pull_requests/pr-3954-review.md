---
pr: 3954
branch: docs/1275-ballot-measure-source
title: "docs(development): local ballot measure source decision (#1275)"
author: claude (cloud worker 6)
reviewed_at: 2026-12-16
reviewer: coordinator
verdict: approve-with-nits
---

# PR Review: docs(development): local ballot measure source decision (#1275)

## Summary
This is a docs-only PR. It records the source decision #1275 asks for: candidates, their coverage and terms, and a starting source (CEDA for California) with a written fallback if CEDA's reuse terms don't allow loading. It follows the scraping rules: Ballotpedia is cited, never collected. Each source claim links to its source. Verdict: approve-with-nits.

## Scope of Change
- Files changed: 1 (new page)
- Areas touched: web_docs
- Commits: 145eba302333 docs(development): local ballot measure source decision (#1275)
- Range reviewed: `f9804fab5446..145eba302333`

## CI Status
| Check | Status |
|---|---|
| Documentation Build | pending at review time (see the PR checks) |
| Frontend Build, Backend Tests, API Types | pending at review time (no code changed) |
| PR conventions | pending at review time |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data: clean. The page holds no figures beyond what the linked sources state (years covered, licences).
- Personal data / privacy: clean.
- Destructive or bulky data changes: clean.

## Strengths
- Honest about the open point: CEDA's reuse licence isn't stated where we looked, so loading waits for it.
- It separates statewide coverage (already done) from the local gap.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- CEDA doesn't cover special districts (water and community services districts), where some fluoridation votes happen. The page says so in the Fit column. The official-results fallback covers those case by case.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first, branch `<type>/<issue>-<slug>` | Yes | #1275, `docs/1275-ballot-measure-source` |
| Conventional Commits | Yes | |
| Docs | Yes | Under `web_docs/docs/development/`, kebab-case, frontmatter |
| Decisions written down | Yes | That's the PR |
| Scraping rules | Yes | Ballotpedia cited only |

## Test Coverage
Docs only. The Documentation Build check covers the page.

## Verdict
approve-with-nits: ready to merge once the required checks are green.
