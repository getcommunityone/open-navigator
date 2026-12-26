---
pr: 5382
branch: feat/5381-ntfy-pipeline-status-card
title: "feat(notify): include 5-stage pipeline summary and status card image in ntfy daily brief"
author: jcbowyer
reviewed_at: 2026-12-25
reviewer: Independent Reviewer PR 5382 (pro)
head_sha: 91173a48b
verdict: approve-with-nits
---

# PR Review: feat(notify): include 5-stage pipeline summary and status card image in ntfy daily brief

## Summary

Independent review against `.claude/review-rubric.md` for PR #5382 on `feat/5381-ntfy-pipeline-status-card`
(closes #5381, Jira `SCRUM-3112`, story `OPS-2.1`), refining the automated heuristic review.

## Scope of Change

- `packages/core-lib/src/core_lib/notify/daily_brief.py`
- `packages/core-lib/tests/test_ntfy_4904.py`
- `web_docs/docs/development/job-alerts.md`

## Scans & Security Checks

- Secrets / credentials: clean (`NTFY_TOPIC`, `NTFY_TOKEN`, `NTFY_REPLY_TOPIC`, `NTFY_HOST` never logged or printed).
- Privacy & `/admin` route safety: clean (`screenshot.is_safe_route` untouched and still refuses `/admin` and `/api/admin`; `render_pipeline_card` emits only aggregate counts, progress bars, 24h deltas, age/running badges, `topic_line`, and `jobs_line`).
- Fail-closed image attachment & private Drive upload: clean (`NTFY_TOKEN` still gates raw attachment; `upload_screenshot_to_drive` unchanged, no `rclone link`).
- Fabricated data / neutral / destructive: clean.
- Subprocess safety: clean (`systemctl --user is-active` with list args, no `shell=True`, `timeout=5`, `check=False`).
- Lazy Pillow import & backwards compatibility: clean (`build_message` is byte-for-byte identical when `pipeline=None` and `active_units=None`).

## Verification

- `ruff check packages/core-lib/src/core_lib/notify/daily_brief.py packages/core-lib/tests/test_ntfy_4904.py` — passed
- `pytest -q packages/core-lib/tests/test_ntfy_4904.py` — `13 passed` in 0.68s
- Live `--dry-run` against `http://127.0.0.1:8001` rendered a `760×560` PNG card (visually inspected, zero clipping or overlaps)
- CodeQL (`actions`, `javascript`, `python`, summary) green on `91173a48b`

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None.

### 🔵 Nit (Minor)

1. `daily_brief.py:92-107`: Validate `urlparse(url).scheme in {"http", "https"}` + `netloc`, guard non-dict JSON payloads (`AttributeError`), and log only `type(exc).__name__` on failure.
2. `daily_brief.py:357-402`: Missing or `None` stage rows render as `0` instead of `"—"` in `render_pipeline_card`.
3. `daily_brief.py:420`: `delta == 0` formats as `"+0 in 24h"` (`delta > 0` reads cleaner).
4. `daily_brief.py:349-360`: Normalize naive `now` to UTC at entry of `render_pipeline_card`.
5. `web_docs/docs/development/job-alerts.md:158,161`: Minor doc precision around `hourly.conf` (not shipped in git) and `city_batch_load` fallback display.
6. `packages/core-lib/tests/test_ntfy_4904.py:234-335`: Optional coverage gaps (`active_pipeline_units`, `fetch_pipeline_snapshot` happy path / malformed JSON, `render_pipeline_card` edge cases, `main()` `--no-pipeline` fallback).

## Verdict

**approve-with-nits**
