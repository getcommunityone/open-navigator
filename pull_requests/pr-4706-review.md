---
pr: 4706
branch: feat/4405-find-council-layers
title: "feat(ingestion): add read-only council district layer finder CLI (#4405)"
author: jcbowyer
reviewed_at: 2026-12-19
reviewer: reviewer (read-only swarm reviewer)
head_sha: 59e3a15cfeb0be76de64069b8aeacf6ca8e11a24
verdict: approve-with-nits
---

# PR Review: feat(ingestion): add read-only council district layer finder CLI (#4405)

## Summary
Adds the read-only discovery CLI `packages/ingestion/src/ingestion/law_areas/find_council_layers.py` (`python -m ingestion.law_areas.find_council_layers --state AL [--limit N] [--delay 1.5] [--json]`), mocked `httpx.MockTransport` unit tests (`test_find_council_layers_4405.py`), and docs in `web_docs/docs/development/council-districts.md`. Queries ArcGIS Online sequentially with `open-navigator` `USER_AGENT`, stops immediately on HTTP 403/429, detects district/member/contact fields and `owner_match` signals, flags already-seeded jurisdictions, and never writes to `law_area_boundary_layer.csv` or the warehouse. Verdict: **approve-with-nits**.

## Scope of Change
- Files changed: 3 (+551 / -1)
- Areas touched: packages/ingestion / web_docs
- Commits: `59e3a15cf` feat(ingestion): add read-only council district layer finder CLI (#4405)

## CI Status
| Check | Status |
|---|---|
| Trusted author / PR conventions / CI - Build & Test / CodeQL | Pending at review time (must pass before merge) |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** clean.
- **Fabricated data:** clean (tests use mocked transport; live AL top-5 smoke test verified Tuscaloosa's real seeded layer).
- **Personal data / Privacy and data ethics:** clean. Reuses `open-navigator` `USER_AGENT`, runs sequentially with `--delay`, raises `StopFetching` immediately on HTTP 403/429.
- **Nonprofit and neutral:** clean.
- **Destructive or bulky data changes:** clean (strictly read-only; zero DB or seed writes).

## Strengths
- Exact match to `#4405`'s CLI contract; right use of `Refs #4405` while human-verified seed additions remain separate.
- Clean reuse of `USER_AGENT`, `_dsn`, and `StopFetching`.
- Zero-network unit tests (`10 passed`).
- Zero overlap with open PRs `#4699` and `#4700`.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
None.

### 🔵 Nits / suggestions (Minor)
- `packages/ingestion/src/ingestion/law_areas/find_council_layers.py:324`: `is_council_layer_name` applies `_NON_COUNCIL_RE` to `layer_name` only; checking `title` too would reduce noisy hits.
- `find_council_layers.py:233`: `"al"` in `_GENERIC_GOV_HOSTS` is redundant under `len(t) >= 4`.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Branch `feat/4405-find-council-layers` (slug 19 chars <= 40); `Refs #4405`; Jira Attributes table (`CORE` / `CORE-4.2`) |
| Conventional Commits | Yes | `feat(ingestion): ...` |
| New Python in `packages/` | Yes | `python -m ingestion.law_areas.find_council_layers` |
| Telemetry and logging | Yes | Uses `loguru` |
| Docs | Yes | Updates `web_docs/docs/development/council-districts.md` |
| Tests | Yes | `pytest` `10 passed`, `ruff` clean |
| Author trust | Yes | `jcbowyer` |

## Test Coverage
- Reported locally: `pytest packages/ingestion/tests/test_find_council_layers_4405.py packages/ingestion/tests/test_law_area_boundaries.py` (`10 passed`), `ruff` clean, live AL top-5 smoke test.
- Pending in CI: remaining required checks.

## Verdict
**approve-with-nits** — Ready to squash-merge once all required CI checks are green on the latest commit.
