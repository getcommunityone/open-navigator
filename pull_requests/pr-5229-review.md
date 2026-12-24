---
pr: 5229
branch: feat/3345-meeting-metadata-check
title: "feat(meetings): check the place and date heard against the government on file (#3345)"
author: jcbowyer
reviewed_at: 2026-12-24
reviewer: github-actions
head_sha: 0572f3b5b9773c38b50c3c4b95078056d90d4f60
verdict: approve
---

# PR Review: feat(meetings): check the place and date heard against the government on file (#3345)

## Summary

Automated review (#648) for PR #5229 on `feat/3345-meeting-metadata-check`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/models/marts/_schema_meeting_metadata_check.yml`
- `dbt_project/models/marts/meeting_metadata_check.sql`
- `dbt_project/models/staging/meetings/_schema_stg_meeting_pass2.yml`
- `dbt_project/models/staging/meetings/stg_meeting_pass2.sql`
- `dbt_project/seeds/_schema_reviewed_meeting_metadata.yml`
- `dbt_project/seeds/reviewed_meeting_metadata.csv`
- `dbt_project/seeds/youtube_channel_attribution_override.csv`
- `dbt_project/tests/assert_meeting_metadata_reviewed_3345.sql`
- `packages/llm/src/llm/claude/load_pass2.py`
- `packages/llm/src/llm/claude/meeting_pass2.py`
- `packages/llm/src/llm/claude/pass2_chunking.py`
- `packages/llm/src/llm/gemini/audio_extract.py`
- `packages/llm/tests/test_meeting_date_heard_3345.py`
- `packages/llm/tests/test_pass2_chunking_3443.py`
- `web_docs/docs/development/meeting-reading-tables.md`

## CI Status

See the PR checks on `0572f3b5b977`.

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
