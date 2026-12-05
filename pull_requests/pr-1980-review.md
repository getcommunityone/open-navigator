---
pr: 1980
branch: fix/700-discover-wait-for-vpn
title: "fix(scrapers): Discover waits for VPN and retries instead of exiting"
author: jcbowyer
reviewed_at: 2026-12-05
reviewer: subagent and coordinator
verdict: approve
---

# PR Review: fix(scrapers): Discover waits for VPN and retries instead of exiting

## Summary
Adds `scrapers.youtube.vpn_guard.wait_until_vpn_up(what, poll_seconds=..., stop_event=...)` honoring `VPN_WAIT_POLL_SECONDS` (default 30s) and wraps `load_missing_county_channels` startup, state boundaries, per-county discovery, and channel-identity resolution so a `VpnRequiredError` mid-discover waits until `require_vpn()` passes and retries the same county instead of aborting the process. Inner `VPN_FLAP_GRACE_SECONDS` waiting is suppressed via thread-local state while inside the poll loop so each poll sleeps once per interval, and the first failure still logs `"Surfshark is off"` so the batch-jobs dashboard surfaces VPN-down status while waiting. Review findings (cancellable `stop_event` for `asyncio.to_thread`, `math.isfinite` guard in `_env_seconds`, stale `dataops-walkthrough.md` line, and touched `I001` import sorting) were verified and fixed on the branch. Verdict: `approve`.

## Scope of Change
- Files changed: 6 (+310 / -32, excluding this review file)
- Areas touched: packages / web_docs
- Commits:
  - `68da2523` fix(scrapers): wait for VPN and retry mid-discover instead of exiting
  - `bfd02db4` docs(pr-1980): auto-write rubric review [skip review]
  - follow-up commit addressing review findings (stop_event cancellation, finite env parse, docs sentence, import sort)
- Range reviewed: `origin/main..HEAD`

## CI Status
| Check | Status |
|---|---|
| PR conventions | pass (on `bfd02db4`; re-running on updated head) |
| Documentation Build | pass (on `bfd02db4`; re-running on updated head) |
| Frontend Build | pass (on `bfd02db4`; re-running on updated head) |
| API Types | pass (on `bfd02db4`; re-running on updated head) |
| Backend Tests | re-running on updated head |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** clean — no credentials, API keys, tokens, cookies, or unmasked IPs.
- **Fabricated data in a served path:** clean — `api/` and `web_app/src/` are untouched.
- **Personal data / Privacy and data ethics (#1080):** clean — preserves fail-closed VPN protection for YouTube traffic; no personal data or policy violations.
- **Destructive or bulky data changes:** clean — no deletions in `data/cache/`, no raw files committed, no out-of-dbt schema edits.

## Strengths
- Cleanly reuses `vpn_guard.require_vpn()` with thread-local suppression of `_recheck_through_flap`, avoiding double sleeps without breaking zero-arg test mocks of `require_vpn`.
- Preserves `_VPN_DOWN_RE` dashboard visibility while waiting by logging the `VpnRequiredError` message on first failure.
- Cancellation-safe `stop_event` lets `asyncio.to_thread` exit immediately on task cancellation / `SIGINT`.
- Strong unit coverage across `vpn_guard` and `load_missing_county_channels` with fake clocks, sleepers, and mocked discovery.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
- ~~`packages/scrapers/src/scrapers/youtube/load_missing_county_channels.py` & `vpn_guard.py`: uncancellable `asyncio.to_thread(wait_until_vpn_up, ...)` thread on `SIGINT` / task cancel.~~ **Fixed** via optional `stop_event: threading.Event | None` set in `except BaseException:` inside `_run_with_vpn_wait` and covered by `test_wait_until_vpn_up_stops_when_stop_event_is_set`.

### 🔵 Nits / suggestions (Minor)
- ~~`web_docs/docs/development/dataops-walkthrough.md:78`: stale sentence saying a VPN failure in Discover stops the Run all chain.~~ **Fixed.**
- ~~`packages/scrapers/src/scrapers/youtube/vpn_guard.py`: reject non-finite values (`inf`/`nan`) in `_env_seconds`.~~ **Fixed** and covered in `test_wait_poll_env_parsing`.
- ~~`packages/scrapers/src/scrapers/youtube/load_missing_county_channels.py`: `I001` import sorting on touched import blocks.~~ **Fixed.**

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Pass | Branch `fix/700-discover-wait-for-vpn`, `Closes #700`, issue has all 4 sections |
| Conventional Commits | Pass | Conventional Commit subjects with Co-authored-by trailer |
| No fabricated data | Pass | Scan clean |
| New Python in `packages/` | Pass | All changes in `packages/scrapers/` |
| dbt for transformations | N/A | No SQL transformations added |
| Naming / Keys / Calendar years | N/A | No schema/wire changes |
| Scope label / Match evidence | N/A | No frontend UI changes |
| Docs | Pass | Updated `web_docs/docs/development/batch-jobs-discover.md` and `dataops-walkthrough.md` |
| Telemetry and logging | Pass | Uses `loguru` |
| Tests | Pass | Regression tests cover `VPN_WAIT_POLL_SECONDS`, wait/retry, cancellation, and `discover_channels` retry |
| Shared libraries | Pass | Ran `packages/scrapers/tests/` (521 passed), dependent `packages/ingestion/tests/` (1073 passed), and batch-jobs API tests (27 passed) |

## Test Coverage
- Locally ran `packages/scrapers/tests/` (521 passed, 2 skipped), `packages/ingestion/tests/` (1073 passed, 1 skipped), `tests/test_batch_job_launch_inactivity.py` & `tests/test_batch_job_stage_controls_761.py` (27 passed), targeted re-run after review fixes (66 passed), and `web_docs` Docusaurus build (succeeded).

## Verdict
`approve` — all scans clean, review findings addressed and verified with tests, ready to squash-merge once CI checks are green on the head commit.
