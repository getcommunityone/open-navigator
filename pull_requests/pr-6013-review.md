---
pr: 6013
branch: fix/6010-reels-embed-blocked
title: "fix(reels): clips YouTube won't play on other sites play from archive.org, or leave Reels (#6010)"
author: jcbowyer
reviewed_at: 2027-01-01
reviewer: github-actions
head_sha: 0df6e8433f8be0fb7b91f6a174af607a1ccd4f83
verdict: approve
---

# PR Review: fix(reels): clips YouTube won't play on other sites play from archive.org, or leave Reels (#6010)

## Summary

Automated review (#648) for PR #6013 on `fix/6010-reels-embed-blocked`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/reels.py`
- `dbt_project/contracts/reel.odcs.yaml`
- `dbt_project/models/marts/_schema_reel.yml`
- `dbt_project/models/marts/reel.sql`
- `dbt_project/models/staging/_schema_stg_youtube__embed_blocked.yml`
- `dbt_project/models/staging/_staging.yml`
- `dbt_project/models/staging/stg_youtube__embed_blocked.sql`
- `dbt_project/seeds/_schema_youtube_archive_copy_seed.yml`
- `dbt_project/seeds/youtube_archive_copy_seed.csv`
- `packages/hosting/src/hosting/topic_nightly.py`
- `packages/hosting/tests/test_topic_nightly_4582.py`
- `packages/scrapers/src/scrapers/youtube/check_reel_embeds.py`
- `packages/scrapers/tests/test_check_reel_embeds_6010.py`
- `tests/db/test_reel_embed_blocked_6010.py`
- `tests/test_api_reels_file_clips_5702.py`
- `web_app/src/components/reels/FileReelPlayer.skip.test.tsx`
- `web_app/src/components/reels/FileReelPlayer.test.tsx`
- `web_app/src/components/reels/FileReelPlayer.tsx`
- `web_app/src/components/reels/ReelStage.fileClip.test.tsx`
- `web_app/src/components/reels/ReelStage.tsx`
- `web_app/src/components/reels/fileReelPlayer.ts`
- `web_app/src/components/reels/useClipPlayer.test.ts`
- `web_app/src/components/reels/useClipPlayer.ts`
- `web_app/src/lib/api.types.ts`
- `web_app/src/utils/reels.ts`
- `web_docs/docs/development/reels-design.md`

## CI Status

See the PR checks on `0df6e8433f8b`.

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
