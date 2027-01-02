---
pr: 6080
branch: perf/6077-side-reasons-workers
title: "perf(side-reasons): parallelize token counting and tagging with --workers"
author: jcbowyer
reviewed_at: 2027-01-02
reviewer: research-subagent
head_sha: 9a1405de9
verdict: approve-with-nits
---

# PR Review: perf(side-reasons): parallelize token counting and tagging with --workers (#6077)

## Summary
Adds concurrent token counting and tagging (`--workers`, default `8`, validated `>= 1`), prompt-cache-friendly job sorting by `(proposition_slug, video_id, turn_id)`, per-side `PendingRequests` files, and retry handling for `RateLimitError` / HTTP `429` / `529` in `packages/llm/src/llm/claude/side_reasons.py`. All mutable run state stays on the main thread, and worst-case reservation keeps concurrent in-flight work within `--cap-usd`.

Both Should-fix items from the independent review were resolved in the follow-up commit on this branch:
1. `_settle` now catches per-future exceptions, logs the error, decrements `in_flight_reserved` in `finally`, and drains/writes all remaining finished paid futures before re-raising.
2. `call_tagger` now checks `isinstance(err, anthropic.RateLimitError)` or `status_code in (429, 529)` with jittered backoff, covered by `test_call_tagger_retries_rate_limit_error_and_records_cost`.

## Scans
- Secrets: clean
- Fabricated data: clean (test fixtures only)
- Personal data & privacy: clean
- Nonprofit & neutrality: clean
- Content safety: clean
- Destructive / bulky data changes: clean

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
Resolved:
- `_settle` exception draining & `finally` reservation release.
- Explicit `RateLimitError` / `429` / `529` status check with jitter and unit test coverage.

### 🔵 Nits / suggestions (Minor)
- `lock` in `run()` is defensive only (all state mutation executes on the main thread).
- Sequential and parallel write/log blocks could share a small helper in a future cleanup.
- First batch for each new `proposition_slug` may issue up to `workers` cache writes before the cache warms (bounded by `worst_case_usd`).

## Verification
- `PYTHONPATH=/home/developer/projects/on-6077/packages/llm/src pytest packages/llm/src/llm/claude/tests/test_side_reasons.py tests/test_brand_name.py -q` — 35 passed.
- `ruff check packages/llm/src/llm/claude/side_reasons.py packages/llm/src/llm/claude/tests/test_side_reasons.py` — clean.
- Required GitHub CI checks verified green before merge.

## Verdict
`approve-with-nits` — ready to merge once required GitHub CI checks are green.
