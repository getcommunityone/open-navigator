---
pr: 5724
branch: feat/5716-civicplus-board-names
title: "feat(platforms): keep the board name CivicPlus gives each agenda (#5716)"
author: jcbowyer
reviewed_at: 2026-12-30
reviewer: github-actions
head_sha: 459672425e34380a3b05c7d8ab68ab17a674b56f
verdict: approve
---

# PR Review: feat(platforms): keep the board name CivicPlus gives each agenda (#5716)

## Summary

Automated review (#648) for PR #5724 on `feat/5716-civicplus-board-names`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/meeting_browse.py`
- `api/routes/meeting_calendar.py`
- `api/routes/town_upcoming_meetings.py`
- `dbt_project/contracts/place_platform_meeting.odcs.yaml`
- `dbt_project/contracts/upcoming_meeting.odcs.yaml`
- `dbt_project/macros/canceled_meeting_title_regex.sql`
- `dbt_project/macros/platform_meeting_file_key.sql`
- `dbt_project/models/marts/_schema_place_platform_meeting.yml`
- `dbt_project/models/marts/_schema_upcoming_meeting.yml`
- `dbt_project/models/marts/place_platform_meeting.sql`
- `dbt_project/models/marts/upcoming_meeting.sql`
- `dbt_project/tests/assert_place_platform_meeting_one_per_body_day.sql`
- `packages/scrapers/src/scrapers/platforms/discover.py`
- `packages/scrapers/src/scrapers/platforms/public_portals.py`
- `packages/scrapers/src/scrapers/platforms/run.py`
- `packages/scrapers/src/scrapers/platforms/store.py`
- `packages/scrapers/tests/fixtures/platforms/civicplus_agenda_center.html`
- `packages/scrapers/tests/test_civicclerk_cancelled_5293.py`
- `packages/scrapers/tests/test_civicplus_board_5716.py`
- `tests/db/test_platform_meeting_key_5716.py`
- `tests/test_api_meeting_calendar.py`
- `tests/test_api_place_meeting_list_4605.py`
- `tests/test_api_town_upcoming_meetings_4400.py`
- `web_docs/docs/development/meeting-platform-readers.md`
- `web_docs/docs/development/upcoming-meetings.md`
- `web_docs/docs/development/whats-new-recent-meetings.md`

## CI Status

See the PR checks on `459672425e34`.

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
