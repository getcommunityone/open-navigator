---
pr: 4166
branch: test/244-live-city-limits-check
title: "test(core): check who governs eight addresses near city limits against the live Census Geocoder"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: coordinator (cloud worker 3)
verdict: approve
---

# PR Review: test(core): check who governs eight addresses near city limits against the live Census Geocoder

## Summary
Closes the last item on #244 with a `live`-marked test that runs the real Census match and `pick_bodies` on eight
public buildings in six states. It covers the three answers the route can give: a city, the county (the unincorporated
Las Vegas Strip next to Las Vegas city limits) and a township, plus a census-designated place that must never govern
(Okemos). The expected values are what Census returned when the test ran live on 2026-12-16; nothing is guessed. CI
skips it. Verdict: approve.

## Scope of Change
- Files changed: 2 (+76 / -1)
- Areas touched: tests / web_docs
- Commits: d2a0f2bbf test(core): check who governs eight addresses near city limits against the live Census Geocoder
- Range reviewed: `5f8eaed19..d2a0f2bbf`

## CI Status
| Check | Status |
|---|---|
| Frontend Build | read before merge (no frontend change) |
| Documentation Build | read before merge |
| Backend Tests | read before merge (the test skips without `RUN_LIVE_TESTS=1`) |
| API Types | read before merge (no API change) |
| PR conventions | read before merge |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data: clean; every expected value came from the live Census answer.
- Personal data: every address is a public building (city halls, township offices, a casino, a mall), never a home.
- Destructive data changes: none.

## Strengths
- Requests go one at a time, a second apart, through the route's own client (identified as `open-navigator`).

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- No Alabama unincorporated case; the county answer is covered by Clark County, NV.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | `test/244-…`, `Closes #244` |
| Conventional Commits | ✅ | |
| Privacy (our users' data) | ✅ | public buildings only; nothing stored |
| Docs | ✅ | `governing-bodies.md` |
| Tests | ✅ | the PR is a test |
| Others | n/a | |

## Test Coverage
`RUN_LIVE_TESTS=1 python -m pytest -q tests/test_governing_body_live_244.py`: 8 passed (2026-12-16). Without it: 8
skipped. Ruff clean.

## Verdict
approve. Merge once the four required checks are green.
