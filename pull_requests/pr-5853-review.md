---
pr: 5853
branch: feat/5814-read-agendas
title: "feat(web_app): a meeting's card says what is on its agenda (#5814)"
author: jcbowyer
reviewed_at: 2026-12-31
reviewer: github-actions
head_sha: cd1407f5c6e308f36cac016ac3575c0e88b9d29f
verdict: approve
---

# PR Review: feat(web_app): a meeting's card says what is on its agenda (#5814)

## Summary

Automated review (#648) for PR #5853 on `feat/5814-read-agendas`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/meeting_browse.py`
- `dbt_project/contracts/place_platform_meeting.odcs.yaml`
- `dbt_project/models/marts/_schema_place_platform_meeting.yml`
- `dbt_project/models/marts/place_platform_meeting.sql`
- `dbt_project/models/staging/_staging.yml`
- `packages/scrapers/src/scrapers/net/direct.py`
- `packages/scrapers/src/scrapers/platforms/agenda_items.py`
- `packages/scrapers/src/scrapers/platforms/doctext.py`
- `packages/scrapers/tests/test_agenda_items_5814.py`
- `packages/scrapers/tests/test_platforms_doctext.py`
- `pull_requests/pr-5853-review.md`
- `tests/db/test_platform_meeting_key_5716.py`
- `tests/test_api_meetings_jurisdiction_id_5479.py`
- `tests/test_api_place_meeting_list_4605.py`
- `web_app/src/api/meetings.ts`
- `web_app/src/components/feed/posts.ts`
- `web_app/src/components/place/AgendaItems.test.tsx`
- `web_app/src/components/place/AgendaItems.tsx`
- `web_app/src/components/place/LatestMeetingsList.tsx`
- `web_app/src/components/place/MeetingHighlights.tsx`
- `web_app/src/lib/api.types.ts`
- `web_app/src/utils/latestMeetingRows.ts`
- `web_app/src/utils/whatsNewCard.test.ts`
- `web_app/src/utils/whatsNewCard.ts`
- `web_docs/docs/development/meeting-platform-readers.md`

## CI Status

See the PR checks on `cd1407f5c6e3`.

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
