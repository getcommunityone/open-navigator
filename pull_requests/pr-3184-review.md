---
pr: 3184
branch: feat/3090-meeting-turns
title: "feat(web): meeting page shows Claude's summary and the speaker-turn transcript (#3090)"
author: jcbowyer
reviewed_at: 2026-12-11
reviewer: github-actions
head_sha: 01e58296d452f1344f4688d039d363a41ddc5b72
verdict: approve
---

# PR Review: feat(web): meeting page shows Claude's summary and the speaker-turn transcript (#3090)

## Summary

Automated review (#648) for PR #3184 on `feat/3090-meeting-turns`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/meetings.py`
- `dbt_project/contracts/meeting_reading_turn.odcs.yaml`
- `dbt_project/contracts/products/open-navigator-public-api.odps.yaml`
- `dbt_project/macros/meeting_reading_name_filter.sql`
- `dbt_project/macros/meeting_reading_turn_filter.sql`
- `dbt_project/macros/publish_public_serving.sql`
- `dbt_project/models/marts/_schema_meeting_reading.yml`
- `dbt_project/models/marts/meeting_reading_turn.sql`
- `dbt_project/tests/assert_meeting_reading_turn_excludes_flagged.sql`
- `dbt_project/tests/assert_meeting_reading_turn_filter_fixtures.sql`
- `dbt_project/tests/assert_meeting_reading_turn_held_back_has_no_text.sql`
- `dbt_project/tests/assert_meeting_reading_turn_no_heard_private_name.sql`
- `packages/hosting/src/hosting/neon/sync_public_to_neon.py`
- `tests/test_api_app_meeting_routes.py`
- `tests/test_api_meeting_summary.py`
- `web_app/src/components/MeetingPlayer.test.tsx`
- `web_app/src/components/MeetingPlayer.tsx`
- `web_app/src/components/SpeakerTurnTranscript.test.tsx`
- `web_app/src/components/SpeakerTurnTranscript.tsx`
- `web_app/src/lib/api.types.ts`
- `web_app/src/pages/MeetingDetail.test.tsx`
- `web_app/src/pages/MeetingDetail.tsx`
- `web_docs/docs/development/meeting-headline-links.md`
- `web_docs/docs/development/meeting-reading-tables.md`

## CI Status

See the PR checks on `01e58296d452`.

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
