---
pr: 3875
branch: feat/244-address-governing-body
title: "feat(api): which body governs an address, city, town or county"
author: claude (cloud worker 5)
reviewed_at: 2026-12-15
reviewer: cloud worker 5 (self-review against the rubric)
verdict: approve-with-nits
---

# PR Review: feat(api): which body governs an address, city, town or county

## Summary
First part of #244 (Refs). Adds `GET /api/governing-body?address=`, which asks the public Census Geocoder (`geographies/onelineaddress`) which incorporated place, county subdivision and county hold an address. It picks the governing body (place, then active town or township, then county) and matches the GEOIDs to `jurisdictions.geoid`. The contract is written on the issue. Verdict: approve-with-nits.

## Scope of Change
- Areas touched: api (new route, registered in `main.py` and `app.py`), tests, web_docs
- Range reviewed: `origin/main...feat/244-address-governing-body`

## CI Status
| Check | Status |
|---|---|
| Frontend Build | see PR checks |
| Documentation Build | see PR checks |
| Backend Tests | see PR checks |
| API Types | see PR checks |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: none. The Census geocoder needs no key.
- Fabricated data: none. A body we don't hold keeps its Census name with a null `jurisdiction_id`, never a guessed id. An unmatched address returns nulls.
- Personal data: the user's address is sent to the Census geocoder for the lookup. It is never stored, and log lines carry only the exception type (AGENTS.md, our users' data).
- Destructive data changes: none.

## Rules checked
- Scraping and outside calls: one identified request per lookup (`open-navigator` user agent), with a 20 s timeout, to a public federal API.
- OpenTelemetry span around the lookup; loguru for warnings.

## Findings
### 🔴 Blocking
None.
### 🟡 Should fix
None.
### Nits
- No rate limit or cache on the endpoint. Each call is one Census request. Add a small cache if it gets busy.
- In states where a city sits inside a town (New England, New York), the incorporated place is preferred. That matches local government for most matters, but the docs could name the exceptions once the UI exists.
- No live check against known addresses near city limits yet. It needs network access and is listed on the issue.

## Local checks
- `pytest tests/test_api_governing_body_244.py`: 8 passed, with no network.
- `ruff check`: clean.
