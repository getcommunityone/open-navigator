---
pr: 4026
branch: feat/710-discover-action-summary
title: "feat(scrapers): write Discover's ACTION_REQUIRED summary"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: coordinator (no nested subagent; this session was told not to launch one)
verdict: approve
---

# PR Review: feat(scrapers): write Discover's ACTION_REQUIRED summary

## Summary

Discover now rolls operator-blocking failures into `data/cache/batch_jobs/ACTION_REQUIRED.md` and a run-stamped copy, and logs one line that points at that file. Quota, a missing API key, a VPN wait that ended, and an uploads 403 sit under Action required with a next step. Homepage timeouts and channel-gate or Jev refusals are counted under Other rejects. The unit tests cover the split, the two paths, and the single log line. Local pytest of the new test and the two Discover selection suites passed (21 tests). Required CI was still queued on the one-shot read, so this review does not treat the pull request as ready to merge.

## Scope of Change

- Files changed: 4 (+353 / −21, no generated files)
- Areas touched: packages, web_docs
- Commits: `4faa4a572` feat(scrapers): write a Discover operator summary when a run is blocked
- Range reviewed: `80432374d..4faa4a572`

## CI Status

| Check | Status |
|---|---|
| Frontend Build (TypeScript + Vite) | queued |
| Documentation Build (Docusaurus) | queued |
| Backend Tests (Python) | queued |
| API Types (OpenAPI -> TypeScript) | queued |
| PR conventions (Write pull_requests/pr-N-review.md) | queued |
| mergeable | UNKNOWN |

Read once on `4faa4a572` at 2026-12-16 05:23 UTC. Not polled.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: clean. No keys, tokens, or credentialed URLs in the diff.
- Fabricated data: clean. The summary counts come from the run's reject counter. The docs name the file and the reason codes, not a civic total. Test counts stay in the test.
- Personal data: clean. Example ids in the summary are jurisdiction ids, written under `data/cache/`, not served.
- Destructive data: clean. The writer creates two markdown files. It does not delete `data/cache/` or change a warehouse table.

## Strengths

- The helper name and both paths match the issue contract.
- The first operator block writes the file during the run, and the end of `main` writes it again, with one log line.
- A cancelled VPN wait is recorded and re-raised, so that place is not marked checked.
- Existing Discover tests still pass with `issues` defaulting to unset.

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
| Issue first | Pass | Branch `feat/710-discover-action-summary`. PR says `Closes #710`. Issue has Problem, Done when, Contract, Read first. |
| Conventional Commits | Pass | `feat(scrapers): ...` |
| No fabricated data | Pass | Counts are from the counter. |
| New Python in `packages/` | Pass | `scrapers.youtube.discover_action_log`. Nothing added under `scripts/`. |
| dbt for transformations | Pass | No SQL. |
| Naming | Pass | No new warehouse columns. |
| Keys | Pass | No new public model. |
| Calendar years | Pass | The stamp is a UTC datetime, not a year column. |
| Scope label matches filter | Pass | No scoped page. |
| Match evidence on filtered tiles | Pass | No tiles. |
| Docs | Pass | `web_docs/docs/development/batch-jobs-discover.md` |
| Telemetry and logging | Pass | loguru |
| Tests | Pass | `test_discover_action_log_710.py` |
| Shared libraries | Pass | pytest on `packages/scrapers` tests listed above |

## Test Coverage

`test_discover_action_log_710.py` checks classification, the Action required / Other rejects split, both output paths, the immediate write on the first operator block, and a single log line. `test_load_missing_county_channels_selection.py` and `test_discover_restart_3693.py` still pass. Not run: a live Discover sweep. The summary is written from the same signals the loop already branches on (quota skip, missing key pool, VPN cancel, timeout, gate refusals).

## Verdict

approve

Required checks were queued, so leave the pull request open until they are green.
