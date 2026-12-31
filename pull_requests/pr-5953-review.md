---
pr: 5953
branch: feat/5725-nightly-meeting-platforms
title: "feat(platforms): read agendas, minutes and upcoming meetings every night (#5725)"
author: jcbowyer
reviewed_at: 2026-12-31
reviewer: github-actions
head_sha: 2da639f266f57307ce246235e0c11521e25cae70
verdict: approve
---

# PR Review: feat(platforms): read agendas, minutes and upcoming meetings every night (#5725)

## Summary

Automated review (#648) for PR #5953 on `feat/5725-nightly-meeting-platforms`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/core-lib/src/core_lib/notify/daily_brief.py`
- `packages/core-lib/tests/test_daily_brief_platforms_5725.py`
- `packages/hosting/src/hosting/news_nightly.py`
- `packages/hosting/src/hosting/platform_nightly.py`
- `packages/hosting/src/hosting/topic_nightly.py`
- `packages/hosting/systemd/platform-nightly.service`
- `packages/hosting/systemd/platform-nightly.timer`
- `packages/hosting/tests/test_platform_nightly_5725.py`
- `packages/scrapers/src/scrapers/platforms/agenda_items.py`
- `packages/scrapers/src/scrapers/platforms/discover.py`
- `packages/scrapers/src/scrapers/platforms/doctext.py`
- `packages/scrapers/src/scrapers/platforms/due.py`
- `packages/scrapers/src/scrapers/platforms/http.py`
- `packages/scrapers/src/scrapers/platforms/refused.py`
- `packages/scrapers/src/scrapers/platforms/run.py`
- `packages/scrapers/src/scrapers/platforms/store.py`
- `packages/scrapers/src/scrapers/suiteone/doctext.py`
- `packages/scrapers/src/scrapers/youtube/schema_guard.py`
- `packages/scrapers/tests/test_platforms_doctext.py`
- `packages/scrapers/tests/test_platforms_due_5725.py`
- `packages/scrapers/tests/test_platforms_refused_5725.py`
- `packages/scrapers/tests/test_suiteone_portal_moved.py`
- `pull_requests/pr-5953-review.md`
- `tests/db/test_platform_due_5725.py`
- `web_docs/docs/development/job-alerts.md`
- `web_docs/docs/development/meeting-platform-readers.md`
- `web_docs/docs/development/start-all.md`
- `web_docs/docs/development/upcoming-meetings.md`

## CI Status

See the PR checks on `2da639f266f5`.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets / credentials: clean (heuristic)
- Fabricated data / personal / destructive: see findings

## Strengths

- Automated scans found no secret/credential patterns in added lines.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None from automated heuristics.

### 🔵 Nit (Minor)

None from automated heuristics.

## Verdict

**approve**
