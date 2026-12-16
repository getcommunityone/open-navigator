---
pr: 3832
branch: feat/3500-meeting-thumbnails
title: "feat(ingestion): capture one still frame per non-YouTube meeting recording"
author: cloud worker 3 (Claude Code)
reviewed_at: 2026-12-15
reviewer: cloud worker 3 (self-review against .claude/review-rubric.md)
verdict: approve-with-nits
---

# PR Review: one still frame per non-YouTube meeting recording (#3500, first slice)

## Summary
Adds the capture step of #3500 as a package CLI module (`python -m ingestion.meetings.thumbnails`), not a `scripts/` file. It checks each link is a media file, takes one ffmpeg frame, once, as `open-navigator`, one recording at a time with a pause, and stops the run on a 403, 429, login wall or bot check. The bronze table matches the issue's Contract. It was not run against any real host. Approve with nits.

## Scope of Change
- `packages/ingestion/src/ingestion/meetings/thumbnails.py` (new): `check_url`, `ffmpeg_command`, `capture`, `batch`, `ensure_table`/`save_row`, `main`.
- `packages/ingestion/tests/test_meeting_thumbnails_3500.py` (new, 16 tests).
- `web_docs/docs/development/site-look-and-navigation.md`: #3494 section names the command and table.

## CI Status
Checked on the head commit before merge; see the PR's Checks tab. The ingestion tests are not in the required Backend Tests job; they were run locally (16 passed).

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: none.
- Fabricated data: none; no served path changes.
- Personal data: none. Frames are stills of public government meeting recordings, keyed by meeting id.
- Destructive changes: none. `CREATE TABLE IF NOT EXISTS`; upsert by primary key; a failed capture removes only its own empty output file.
- Scraping rules (AGENTS.md): identifies as `open-navigator`, one host request at a time with a 5 s default pause, stops on 401/403/429 and bot-check or login-wall pages, never retries harder, skips YouTube (thumbnails come from YouTube by id in the reader's browser).

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None. (A ffmpeg timeout would have ended the batch with a traceback; fixed on the branch before this review: `_run` now treats a timeout as no frame.)
### 🔵 Nits / suggestions (Minor)
- The pause is per recording, not per host; a mixed-host batch is slower than it needs to be. Fine for a first run.
- `batch` counts a skipped unsafe id as a fetch toward `--limit` though nothing was fetched.
- The frame offset (120 s) is a guess at "past the slate"; the first real run will show if it needs tuning.
