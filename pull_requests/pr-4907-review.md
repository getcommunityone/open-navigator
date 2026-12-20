---
pr: 4907
branch: feat/4904-ntfy-screenshots-batches
title: "feat(ops): Research Forge-style ntfy alerts with screenshots, daily brief, and city batch load coordinator"
author: jcbowyer
reviewed_at: 2026-12-20
reviewer: coordinator
verdict: approve-with-nits
---

# PR Review: feat(ops): Research Forge-style ntfy alerts with screenshots, daily brief, and city batch load coordinator

## Summary
Adds Research Forge-style plain-language ntfy alerts (`core_lib.notify.ntfy`) with fail-closed Yes/No action buttons (`NTFY_TOKEN` required for one-tap Yes) and HTTP `PUT` screenshot attachments, a Playwright screenshot helper (`core_lib.notify.screenshot`) that refuses admin routes and falls back to `None` cleanly, a daily morning brief (`core_lib.notify.daily_brief` + `ntfy-daily-brief.{service,timer}`), and a small-batch city data load coordinator (`hosting.city_batch_load`) that runs guarded dbt (local warehouse only), moves the local API cache version via `hosting.warm_api`, captures a screenshot, logs to `data/cache/city_batch_load/runs.jsonl`, and notifies over ntfy. All unit tests (33 passed) and `ruff check` pass. Verdict: `approve-with-nits`.

## Scope of Change
- Files changed: 10 (+1285 / -0, excluding generated files)
- Areas touched: packages (`core-lib`, `hosting`), systemd units, docs (`web_docs`)
- Commits: `432f51a7c feat(ops): add Research Forge-style ntfy alerts with screenshots, daily brief, and city batch load coordinator (#4904)` plus lint fixes and this review
- Range reviewed: `9abbffac9..HEAD`

## CI Status
| Check | Status |
|---|---|
| Detect changes | pass |
| Trusted author | pass |
| PR conventions | pending |
| Backend Tests | pending |
| Documentation Build | pending |
| API Types | pending |
| CodeQL | pending |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** clean. Topics and tokens are read strictly from environment variables (`NTFY_TOPIC`, `JOB_WATCH_NTFY_TOPIC`, `NTFY_REPLY_TOPIC`, `NTFY_TOKEN`, `NTFY_HOST`, `JOB_WATCH_NTFY_SERVER`) and never logged, printed, or committed. Pre-commit secret detectors passed.
- **Fabricated data:** clean. No served API or frontend code touched.
- **Personal data / privacy:** clean. Screenshot helper refuses `/admin` and `/api/admin` routes by default.
- **Nonprofit and neutral:** clean. Operational alerts only; plain, neutral wording.
- **Destructive or bulky data changes:** clean. No deletions, no raw data committed, no database tables modified outside dbt. `prune_old_screenshots` caps local PNG cache to 50 files.

## Strengths
- Matches Research Forge's plain-language structure (`plain_body`, `central_time`, `You need to: nothing`, loud priority only when action is needed).
- Reuses existing `JOB_WATCH_NTFY_TOPIC` / `JOB_WATCH_NTFY_SERVER` env vars so existing `~/.config/open-navigator/job-watch.env` works immediately.
- Reuses `hosting.dbt_guard` and `hosting.warm_api` rather than duplicating lock or cache-invalidation logic.
- Graceful fallback when screenshots fail or ntfy topic is unset.
- Comprehensive unit tests for every module and clean docs in `web_docs/docs/development/`.

## Findings
- None blocking.
- 🔵 Nit: On a cold Vite dev server load, `http://localhost:5173/` exceeded the default 20s Playwright timeout during live verification (returned `None` cleanly without failing the alert). Consider raising `timeout_ms` to 30–45s or warming the home page before screenshot capture.
- 🔵 Nit: Consider wiring `core_lib.notify.ntfy` into `hosting.topic_nightly` and `core_lib.job_watch` in a follow-up so all existing alerts also use the plain-language format and attach screenshots.

## Repo rules compliance
| Rule | Status |
|---|---|
| Issue first | pass (`#4904`, branch `feat/4904-ntfy-screenshots-batches`, Jira `SCRUM-2901`, `Closes #4904`) |
| Conventional Commits | pass |
| No fabricated data | pass |
| New Python in `packages/` | pass (`core_lib.notify.*`, `hosting.city_batch_load`) |
| Docs | pass (`job-alerts.md`, `start-all.md`) |
| Logging | pass (`loguru`) |
| Tests | pass (33 passed, `ruff check` clean) |
