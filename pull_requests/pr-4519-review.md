---
pr: 4519
issue: 526
branch: fix/526-backfill-keeps-stored-place
title: "fix(scrapers): YouTube API backfill keeps the place a video is filed under"
author: jcbowyer
reviewed_at: 2026-12-18
reviewer: claude-code (nightly self-patch)
verdict: approve-with-nits
---

# PR Review: fix(scrapers): YouTube API backfill keeps the place a video is filed under

Refs #526 (one slice). Changes `backfill_channel_from_api.upsert_rows`, adds an offline test and a seeded-Postgres test, and adds one paragraph to `youtube-discovery.md`.

## Summary
The hand refill used to overwrite `jurisdiction_id` and the other place columns with whatever place was named on the command line, so the last refill won. It now imports the main loader's keep rule (`_KEEP_OTHER_PLACE_SQL`, `event_title_names_its_jurisdiction`, #778) instead of copying it, and always passes `shared_channel = True`.

## Done when (#526), this slice
- "The loader no longer re-stamps a video already attributed to a different jurisdiction ... (last-writer-wins removed), with a test": ✅ for the API backfill path. `tests/db/test_db_backfill_keeps_stored_place_526.py` fails 2 of 3 on main and passes with the fix. The main loader was already fixed in #778.
- The other Done when lines (the 90-pair review, the LocalView promotion gate, the re-scan) need the warehouse and stay open. The PR says `Refs`, not `Closes`.

## Rubric
- Data pipeline: bronze ingestion only. No SQL transformation moves into Python, and no new names.
- No fabricated data: tests use synthetic rows in a throwaway database.
- Privacy: no person data involved.
- Docs: `web_docs/docs/data-sources/youtube-discovery.md`, "Ownership on re-crawl".
- Tests: `packages/scrapers/tests` gives 1297 passed, and `tests/db` gives 234 passed.

## Findings
### 🔴 Blocking
- None.
### 🟡 Should fix
- None.
### 🔵 Nits
- `shared_channel` is always True. An operator who wants to move a channel's videos on purpose now has to use `youtube_channel_attribution_override` and the repair. That matches #777/#778, and the docs say so.
- The backfill imports a private name (`_KEEP_OTHER_PLACE_SQL`) from the loader module. Promoting it to a public constant would be cleaner, but it is not worth churning the loader for.
- FURB162 at the `fromisoformat` line is already on main.

## Not verified
- No live YouTube API run, and no run against the real warehouse.

## Verdict
approve-with-nits
