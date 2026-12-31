---
pr: 5920
branch: feat/5919-vimeo-captions
title: "feat(scrapers): keep the captions Vimeo serves with a meeting's recording (#5919)"
author: jcbowyer
reviewed_at: 2026-12-31
reviewer: claude-code (read-only reviewer subagent)
head_sha: ae432e9962a6baa86d592bd1fa7f1ab4bc639871
verdict: approve
---

# PR Review: feat(scrapers): keep the captions Vimeo serves with a meeting's recording (#5919)

## Summary

Automated review (#648) for PR #5920 on `feat/5919-vimeo-captions`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/scrapers/src/scrapers/platforms/public_video.py`
- `packages/scrapers/tests/test_platforms.py`
- `web_docs/docs/development/meeting-platform-readers.md`

## CI Status

See the PR checks on `ae432e9962a6`.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets / credentials: clean (heuristic)
- Fabricated data / personal / destructive: see findings

## Strengths

- Automated scans found no secret/credential patterns in added lines.

## Findings

A read-only reviewer read the diff at `490599c` and asked for changes. Every finding below was checked in the code and fixed on this branch.

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

- Fixed: a later crawl that didn't fetch a held meeting's captions put it back in the Whisper queue. `KEEP_CAPTIONS_STATUS` keeps it as `captions`, for every platform.
- Fixed: a platform's captions replaced a paid VidNavigator transcript. `CAPTION_UPSERT` leaves those alone.
- Fixed: a captioned Vimeo meeting could move to `place_transcribed_meeting`, where its card has no page. That model now leaves Vimeo recordings to `place_platform_meeting`.
- Fixed: any error on one video ended the portal's captions. Only a refusal (403, 429, robots) does now.
- Fixed: a refusal on captions stopped later Vimeo lists. Captions are now read after every list.

### 🔵 Nit (Minor)

- Fixed: automatic captions are marked `vimeo_vtt_auto`, and `is_auto_generated` follows it.
- Fixed: captions already held are not fetched again.
- Fixed: the tests now cover an ordinary error, held captions and the list order.

## Checks after the fixes

- `pytest packages/scrapers/tests/test_platforms*.py`: 237 passed.
- The store's statements, run on a scratch Postgres 16: the status is kept, and a VidNavigator row is not replaced.
- Live read of Chicago's archive, nothing written: 28 meetings, and captions for both videos asked.
- Not run: dbt (both SQL edits are one condition each) and a crawl into the warehouse.

## Verdict

**approve**
