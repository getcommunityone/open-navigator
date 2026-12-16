---
pr: 4076
branch: feat/244-governing-body-rate-limit
title: "feat(api): rate-limit the address lookup and keep it out of every cache"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: coordinator (cloud worker 1)
verdict: approve
---

# PR Review: feat(api): rate-limit the address lookup and keep it out of every cache

## Summary
Adds one rate-limit rule covering `/api/governing-body` and its `/officials` route, plus a test pinning the rule and
that neither route is response-cached, so the address is never kept. It needs one line of config, one test and a
docs paragraph. Verdict: approve.

## Scope of Change
- Files changed: 3 (+~20 / -0)
- Areas touched: api / tests / web_docs
- Commits: f3ea82e feat(api): rate-limit the address lookup and keep it out of every cache
- Range reviewed: `9b1ff0c..f3ea82e`

## CI Status
| Check | Status |
|---|---|
| Required checks | read before merge |

## Scans (secrets, fabricated data, personal data, destructive data changes)
All clean. The change reduces exposure: no cache is added, and a test guards against one.

## Strengths
- `rule_for` longest-prefix matching means `/officials` shares the rule; the test checks both paths.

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
| Issue first | Yes | `feat/244-…`, `Refs #244` |
| Conventional Commits | Yes | |
| Privacy (our users' data) | Yes | no address stored or cached |
| Docs | Yes | `governing-bodies.md` |
| Tests | Yes | new test fails without the rule |

## Test Coverage
`pytest tests/test_api_governing_body_244.py` passes locally, including the new test.

## Verdict
approve: merge once the required checks are green.
