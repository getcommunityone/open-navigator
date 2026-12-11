---
pr: 3148
branch: fix/2943-openpublica-links
title: "fix(api): remaining routes link Open Publica meetings to their own recording (#2943)"
author: jcbowyer
reviewed_at: 2026-12-11
reviewer: coordinator (Claude Opus 5.5, /pr-review)
verdict: approve-with-nits
---

# PR Review: fix(api): remaining routes link Open Publica meetings to their own recording (#2943)

## Summary

API paths no longer turn an Open Publica key (`openpublica:<id>`) into a broken YouTube link:
- **Data center caption quotes:** take the recording from `data_center_meeting_mention.video_url`, like the #2932 fix.
- **Governing-body meetings:** keep the row's own `video_url` first, and fall back to a YouTube link only for a
  YouTube-shaped id.
- **Read-review rows:** build the link only for a YouTube-shaped id, otherwise null.
- **Search, chat, provenance and the drill's caption comments:** go through `youtube_watch_url`.

## Scope of Change

9 files, +68/-12: seven API modules and two test files (`tests/test_api_open_publica_links_2943.py` is new).

## CI Status

Required checks were running at review time; merge waits for them. Agent run: 111 tests across the touched routes'
suites passed, plus 16 search tests. Ruff: no new findings in the touched files.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: none.
- Fabricated data: none. A missing link becomes null or empty, never a guessed URL (CLAUDE.md, no fabricated data).
- Personal data: none. Speaker fields are unchanged, and redaction still runs on these routes.
- Destructive data changes: none (read queries only).

## Verification against the issue

- `grep -rn "youtube.com/watch?v=' ||" api/routes` now hits two places. The drill's lean query is guarded by its
  first `WHEN` and says so in a comment. The other three are behind a YouTube-id regex guard.
- The SQL regex `^[A-Za-z0-9_-]+$` rejects `openpublica:` because of the colon, which matches the intent of
  `_YOUTUBE_ID` in `topic_readings.py`.
- Search keeps the row's own `video_url` first, so an Open Publica search result still links to its recording.

## Update after CI (5468e1022)

Backend Tests failed on the first run. `tests/db/test_positions_quotes_real_meetings_1246.py` builds its own
schema, and that schema had no `data_center_meeting_mention`, which the caption-quote query now reads
(`relation "data_center_meeting_mention" does not exist`). The fix adds that table (`video_id`, `video_url`) to the
fixture. The real table exists in the warehouse (information_schema, 2026-12-11). The route code is unchanged.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None.

### 🔵 Nit (Minor)

1. The chat passage citation (`chat_meetings.py:847`) and provenance give `""` or `None` for an Open Publica meeting
   instead of its own recording. That path has no `video_url` in hand. An empty link is right under the
   no-fabrication rule, but a later change could look up `meeting_openpublica.video_url`.
2. The new tests pin SQL text (guards present), not results from a seeded row. That is acceptable for a guard like
   this one. A seeded-row test would be stronger.
3. `meeting_kind_reviews.py` still builds YouTube links for admin YouTube-screen rows. Those rows come from the
   YouTube screen and should never hold an Open Publica key, but nobody has checked.

## Verdict

**approve-with-nits**
