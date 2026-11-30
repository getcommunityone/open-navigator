---
pr: 1573
branch: fix/1569-discover-stops-empty-log
title: "fix(batch-jobs): keep Discover running through VPN route flaps and never show an empty log"
author: jcbowyer
reviewed_at: 2026-11-29
reviewer: coordinator (agent that wrote the change; no independent subagent)
head_sha: 7844acdc1cf715b6bb5f0ba5b89a8d1d07aa19d8
verdict: approve-with-nits
---

# PR Review: fix(batch-jobs): keep Discover running through VPN route flaps and never show an empty log

## Summary

This PR fixes three causes of the Batch Job Status report "Discover keeps stopping with no log" (#1569).
`vpn_guard.require_vpn` now re-checks a failed verdict for a grace window before it raises. Before, a few
seconds of WSL route flap ended a crawl with exit 5. The launch watchdog now compares local-time log timestamps
with UTC `started_at` as datetimes, not strings, so a busy discover run is no longer reaped an hour after it starts.
Every launch log now begins with a header line, and the panel reports "Launched — waiting for the first output"
while the log has no output. Each fix has a regression test, and the touched packages pass their suites. Verdict:
approve-with-nits. The nits are below, and none of them blocks the merge.

## Scope of Change

- Files changed: 6 (+318 / -22) before this review file
- Areas touched: api, packages (scrapers), web_app, web_docs, tests
- Commits: `7844acdc` fix(batch-jobs): keep Discover running through VPN route flaps and never show an empty log;
  `4d9db11a` docs(pr-1573): auto-write rubric review [skip review]
- Range reviewed: `ef0db7ea..7844acdc`

## CI Status

| Check | Status |
|---|---|
| Frontend Build | see PR checks on the review commit (the run on `7844acdc` was in progress when this was written) |
| Documentation Build | same |
| Backend Tests | same |
| API Types | same (no API model or route signature changed) |
| PR conventions | branch `fix/1569-…`, `Closes #1569`, the issue has all four parts |

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: clean. The only IPs are test constants and masked log excerpts (`89.222.x.x`).
- Fabricated data in a served path: clean. The new UI text is a status message, not data.
- Personal data / privacy: clean. The new log header records step, resume count, state count and cohort only.
- Destructive or bulky data changes: clean. Nothing under `data/cache/` is touched or committed.

## Strengths

- The diagnosis comes from the files on disk: the exit codes, the `vpn_guard` reason strings, the 0-byte logs, and
  `launch.json` with `resume_count: 1`.
- The grace loop stays fail-closed. It sends no YouTube request until a check passes, and with no tunnel route it
  never makes an IP lookup (tested). It still raises once the window ends.
- The timezone tests pass under `TZ=UTC`, CST and `TZ=Asia/Tokyo`. The existing tests used to write UTC wall time
  into log lines, which loguru never does. They now write local time.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

None.

### 🔵 Nits / suggestions (Minor)

- `packages/scrapers/src/scrapers/youtube/vpn_guard.py` `_recheck_through_flap`: the grace wait uses `time.sleep`
  while holding `_lock`. Async callers such as discover call `require_vpn` synchronously, so a real outage blocks
  their event loop for up to 90 s before the exit. The pre-existing IP lookups block the same way, and blocking is
  the intended fail-closed behaviour, so this is acceptable. An async variant would be cleaner. Verified by reading
  the call sites (`scrape_http.py:498` inside `async_get_with_vpn_bypass`, `youtube_channel_discovery.py:1061`).
- `api/routes/batch_jobs.py`: `/launch/log` still returns `current_since` as naive local time, while
  `_launch_log_signals` now returns UTC. The frontend `agoFromIso` reads naive ISO as local time, so the display
  is correct. Returning UTC there too would make the two consistent.
- Ruff reports pre-existing `UP045`/`UP017` style debt in `batch_jobs.py` and `vpn_guard.py`. The new code follows
  each file's existing style (`Optional`, `timezone.utc`), and this PR adds no new rule classes.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | #1569, with Problem, Done when, Contract and Read first |
| Conventional Commits | ✅ | co-author trailer present |
| No fabricated data | ✅ | |
| New Python in `packages/` | ✅ | nothing in `scripts/` |
| dbt for transformations | n/a | |
| Naming / Keys / Calendar years | n/a | |
| Scope label / match evidence | n/a | |
| Docs | ✅ | `web_docs/docs/development/batch-analysis-light-full-design.md`, "Update 2026-11-29" |
| Telemetry and logging | ✅ | loguru warning and info lines for grace start and recovery |
| Tests | ✅ | flap recovery, tunnel flap without lookups, still-raises, env parsing, local-time activity, datetime max, header line |
| Shared libraries | ✅ | full `packages/scrapers/tests` run (492 passed with the VPN-touching root tests) |

## Test Coverage

Run locally with the worktree code on `PYTHONPATH`:

- `pytest packages/scrapers/tests tests/test_policy_transcript_cache.py tests/test_transcript_api_client.py
  tests/test_batch_job_launch_inactivity.py`: 492 passed, 2 skipped.
- `pytest tests/test_api_batch_jobs.py tests/test_batch_job_stage_controls_761.py tests/test_batch_job_dashboard_slim.py
  api/tests -k "batch or launch"`: 35 passed.
- `tests/test_batch_job_launch_inactivity.py` under `TZ=UTC` and `TZ=Asia/Tokyo`: 17 passed each.
- `web_app`: `tsc --noEmit` clean.
- Smoke: `python -m scrapers.youtube.vpn_guard` returned `vpn_up: true`, via eth2 against home eth1. It makes no
  YouTube or paid calls.

Not covered: the panel text change has no component test, because the page has no test harness.

## Verdict

**approve-with-nits.** Merge once the required checks are green on the latest commit.
