---
pr: 4863
branch: feat/3036-topic-map-date-switch
title: "feat(map): add date window to question-readings via topic_meeting_reading (#3036)"
author: jcbowyer
reviewed_at: 2026-12-20
reviewer: reviewer
verdict: approve-with-nits
---

# PR Review: feat(map): add date window to question-readings via topic_meeting_reading (#3036)

## Summary

Adds contracted `gold.topic_meeting_reading` (per-meeting counts behind `topic_place_reading`,
keeping nullable `meeting_date`; counts only, zero words or names), ODCS/ODPS contracts,
`publish_public_serving.sql`, parity test `assert_topic_meeting_reading_matches_place_reading`,
`?window=quarter|year|all` on `GET /api/topics/{topic}/question-readings` with honest fallback
to `window="all", since=None` when the mart is absent, `ReadsWindowSwitch` / `ReadsMenus` /
`ReadsSummary` / `useQuestionReads` reusing `homeWindow.ts`, regenerated `api.types.ts`, and
docs in `meeting-reading-tables.md`. Leaves `#3036` open (`Refs #3036`) for the deferred live
`dev` build behind `pid 657884`.

## Scope of Change

- `api/routes/topic_question_readings.py`
- `dbt_project/contracts/products/open-navigator-public-api.odps.yaml`
- `dbt_project/contracts/topic_meeting_reading.odcs.yaml`
- `dbt_project/macros/publish_public_serving.sql`
- `dbt_project/models/marts/_schema_meeting_reading.yml`
- `dbt_project/models/marts/topic_meeting_reading.sql`
- `dbt_project/tests/assert_topic_meeting_reading_matches_place_reading.sql`
- `tests/test_api_topic_question_readings.py`
- `tests/test_api_topic_question_readings_window_3036.py`
- `web_app/src/api/questionReadings.ts`
- `web_app/src/components/home/ReadsMenus.tsx`
- `web_app/src/components/home/ReadsSummary.tsx`
- `web_app/src/components/home/ReadsWindowSwitch.test.tsx`
- `web_app/src/components/home/ReadsWindowSwitch.tsx`
- `web_app/src/components/home/compareLayers.test.ts`
- `web_app/src/components/home/questionReads.test.ts`
- `web_app/src/hooks/useQuestionReads.tsx`
- `web_app/src/lib/api.types.ts`
- `web_docs/docs/development/meeting-reading-tables.md`

## CI Status

Pending on `147fdb3f2` (`CI - Build & Test`, `PR conventions`, `Trusted author`, `CodeQL`
queued/in progress at review time). Author reported: read-only `dev` parity (`13,943` rows /
`13,943` distinct PKs / `13,939` dated / `parity_diffs = 0`), pytest `35 passed`, `ruff` clean,
`dbt parse --quiet` exit `0`, Vitest `73 passed`, `tsc --noEmit` exit `0`.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None.

### 🔵 Nit (Minor)

- `#3036` comment `issuecomment-7880798218` said `"synced to Neon like topic_place_reading"`;
  both `topic_place_reading` and `topic_meeting_reading` are in `sync_public_to_neon.py`
  `NON_SERVING` (kept off Neon). Corrected in `issuecomment-7880956309`.
- `_topic_question_readings_uncached` duplicates the 6-query block for `since_date is not None`
  vs `else`; optional DRY cleanup later.

## Verdict

**approve-with-nits**
