---
pr: 3466
branch: feat/3465-facebook-meeting-downloader
title: "feat(meetings): save public Facebook meetings one at a time and read them onto the topic maps"
author: jcbowyer
reviewed_at: 2026-12-13
reviewer: github-actions
head_sha: 9e4b57aff296477d49bac20165ebbb5084d97d53
verdict: approve
---

# PR Review: feat(meetings): save public Facebook meetings one at a time and read them onto the topic maps

## Summary

Automated review (#648) for PR #3466 on `feat/3465-facebook-meeting-downloader`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `AGENTS.md`
- `dbt_project/models/marts/meeting_reading.sql`
- `dbt_project/models/staging/_sources_manual_recording.yml`
- `dbt_project/models/staging/meetings/_schema_stg_manual_recording.yml`
- `dbt_project/models/staging/meetings/stg_manual_recording.sql`
- `packages/ingestion/src/ingestion/manual_recording/__init__.py`
- `packages/ingestion/src/ingestion/manual_recording/facebook.py`
- `packages/ingestion/src/ingestion/manual_recording/store.py`
- `packages/ingestion/tests/test_facebook_manual_recording_3465.py`
- `packages/llm/src/llm/gemini/openpublica_audio.py`
- `packages/llm/tests/test_openpublica_local_file_3465.py`
- `packages/mcp-server/src/navigator_mcp/meeting_lookup_admin.py`
- `web_docs/docs/development/facebook-meeting-downloader.md`
- `web_docs/docs/development/privacy-and-data-ethics.md`

## CI Status

See the PR checks on `9e4b57aff296`.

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
