---
pr: 4007
branch: feat/3783-text-alerts-job
title: "feat(alerts): text alert job for confirmed items, one a day, within quiet hours and the monthly limit"
author: cloud worker 3 (Claude Code)
reviewed_at: 2026-12-16
reviewer: cloud worker 3 (coordinator)
verdict: approve-with-nits
---

# PR Review: feat(alerts): text alert job for confirmed items, one a day, within quiet hours and the monthly limit

## Summary
Adds `python -m core_lib.notify.text_alerts`. It texts confirmed readers one confirmed item a day, between 9:00 and
20:00 local, and stops at the monthly limit, reporting how many readers were left out. Dry run is the default. It
also adds migration 124 (`alert_match.text_send_id`). The review removed the column from the `AlertMatch` ORM model:
an unmigrated database would otherwise fail every ORM read of `alert_match`, and the job uses raw SQL anyway. Tests
pass on a throwaway Postgres.

## Scope of Change
- Files changed: 9 (job, topic_alerts hook, notify docstring, migration 124, two test files, the email DB fixture, design page, this review)
- Areas touched: packages/core-lib, packages/hosting migrations, tests, web_docs
- Range reviewed: `origin/main..feat/3783-text-alerts-job`

## CI Status
| Check | Status |
|---|---|
| Required checks | read on the head commit before merge |

## Scans (secrets, fabricated data, personal data, destructive data changes)
Clean. There are no secrets. Every log line holds counts or a reason only (lines 506, 542, 559, 603): no number, code,
body or user id. Text wording is copied from `topic_upcoming` rows. The migration only adds a nullable column with
an FK (ON DELETE SET NULL). Nothing sends: the default transport is console, the default mode is dry run, and an unset
limit sends nothing.

## Strengths
- The one-a-day claim, the send and the `text_send_id` mark happen in one transaction.
- Places with an unknown zone get the intersection window, so no reader is texted early or late.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None (the ORM mapping was fixed in this PR).
### 🔵 Nits / suggestions (Minor)
- The 1 s pacing sleeps inside the run; fine at today's scale, revisit if readers grow past a few thousand a run.

## Repo-Rule Compliance
| Rule | Status |
|---|---|
| New Python in packages/, CLI as `python -m` | ✅ |
| Loguru, no personal data in logs | ✅ |
| Contact (no automatic sending) | ✅ dry run, owner sets transport and limit |
| Docs with the change | ✅ weekly-email-and-alerts-design.md |

## Test Coverage
Offline tests (wording, segment fit, window, CLI) plus Postgres tests: confirmed only, one a day, quiet hours, unknown
zone, monthly limit and left-out count, unset limit, failed send, dry run, and no number or body in the logs. 114
passed with `REQUIRE_DB_TESTS=1`.

## Verdict
approve-with-nits
