---
pr: 5744
branch: feat/5702-reels-every-timed-meeting
title: "feat(reels): add Open Publica MP4 topic clips and file player (#5702)"
author: jcbowyer
reviewed_at: 2026-12-31
reviewer: gemini-pro
head_sha: 5fbd0dd33
verdict: approve-with-nits
---

# PR Review: feat(reels): add Open Publica MP4 topic clips and file player (#5702)

## Summary

PR #5744 expands Reels topic clips to cover 2025+ YouTube recordings and Open Publica recordings with direct `http(s)` video files (`.mp4`, `.m4v`, `.webm`, `.mov`), adds an HTML5 `<video>` player (`FileReelPlayer`) using `#t=start,end` Media Fragments, wires `player` and `media_url` through dbt, the API, and the frontend, adds partial safety indexes locked to `api/content_safety.py::UNSAFE_PG_PATTERN`, and rewrites `q=` search SQL to use bound per-word `ILIKE` predicates with a `DISTINCT ON` CTE join.

All four mandatory scans pass, existing safety/privacy/minor exclusions and `origin/main` behaviors (#5763 decisions-first order, #5781 town-first order, #5788 single Play button, `!isFile` gating for `ClipCaptions`) are preserved, and YouTube-first deduplication is thorough (including the alphabetical tie-breaker fix for `'openpublica:'` vs `'p'..'z'`). Verdict is **approve-with-nits**: no blocking defects were found, two targeted automated tests are missing (Should fix), and `Backend Tests (Python)` was still `IN_PROGRESS` on `5fbd0dd33` at review time and must complete green before merge.

## Scope of Change

- Files changed: 41 (+1,125 / -119, excluding generated `web_app/src/lib/api.types.ts` at +16 / -0; 42 total including it)
- Areas touched: `api`, `dbt_project`, `packages/hosting` (test), `tests`, `web_app`, `web_docs`, `pull_requests`
- Range reviewed: `24e461fd38fafbe6ba95267a0c4d6bbf6a26f07e..5fbd0dd33e5a707f603f07c5e93bc43be09d846c`

## CI Status

Snapshot from `gh pr view 5744 --json statusCheckRollup` on head `5fbd0dd33`:

| Check | Status |
|---|---|
| Frontend Build (TypeScript + Vite) | COMPLETED — SUCCESS |
| Documentation Build (Docusaurus) | COMPLETED — SUCCESS |
| Backend Tests (Python) | IN_PROGRESS (must finish green before merge) |
| API Types (OpenAPI -> TypeScript) | COMPLETED — SUCCESS |
| PR conventions (linked issue) | COMPLETED — SUCCESS |
| Write pull_requests/pr-N-review.md | COMPLETED — SUCCESS |
| Trusted author | COMPLETED — SUCCESS |
| CodeQL (actions, javascript-typescript, python) | COMPLETED — SUCCESS |
| Detect Docker-relevant changes | COMPLETED — SUCCESS |

## Scans (secrets, fabricated data, personal data, destructive data changes)

- **Secrets / credentials:** clean. Regex scan across `origin/main...HEAD` found no API keys, tokens, passwords, credentialed URLs, `.env` content, or cookie files (only a JSDoc comment mentioning `http://`).
- **Fabricated data in a served path:** clean. No invented or placeholder figures in `api/` or non-test `web_app/src/`. Counts in `web_docs/docs/development/reels-design.md` reflect warehouse verification; test files use labelled stand-ins (`SAMPLE_MP4`, `Testville`).
- **Personal data / privacy and data ethics:** clean. `dbt_project/models/intermediate/int_reel_topic_clip.sql` applies every school-board, school-name, youth, under-18, first-person-status, home-address, own-story, and unsafe-speech filter equally to Open Publica clips, plus recap/event-title exclusions. Skipping `_filter` for `kind == "topic"` in `api/reel_search.py` (lines 107, 110) is safe because topic clips expose only curated topic names (`civicsearch_topic.name`), government/body names (not in `_FILTERED`), and `NULL` `decision_statement`/`outcome`, and `api/routes/reels.py::list_reels` still runs `redact_response(..., SNIPPET_FIELDS | {"outcome"})` on every served page.
- **Nonprofit and neutral / content safety:** clean. `safe_sql()` and Python `is_unsafe()` remain active on all queries; `reel_unsafe_listing_pattern()` in `dbt_project/macros/reel_topic_rules.sql` matches `api/content_safety.py::UNSAFE_PG_PATTERN` verbatim and is locked by `tests/test_reel_topic_rules_5698.py`. No position on legislation, ballot measures, candidates, parties, or religion; `NeutralLineNote` remains on `ReelsPage.tsx` and `ReelDetails.tsx`; headlines open `/meetings/openpublica/:id`, never external source URLs. No CareQuest references.
- **Destructive or bulky data changes:** clean. No `data/cache/` deletions, no raw dumps, no warehouse DDL outside dbt.

## Strengths

- **SQL injection safety:** In `api/routes/reels.py` lines 140–189, all search words come from `search_words(q)` (`[^\W_]+`) and are bound as asyncpg parameters (`f"%{w}%"` → `${p}::text`); only fixed SQL text and integer parameter slots are interpolated.
- **Lockstep safety regex:** `tests/test_reel_topic_rules_5698.py` asserts exact equality between `reel_unsafe_listing_pattern()` and `api/content_safety.py::UNSAFE_PG_PATTERN`, keeping `reel.sql` partial indexes aligned with `safe_sql()`.
- **Correct YouTube-first dedup & alphabetical tie-breaker fix:** `int_reel_topic_clip.sql` deduplicates across `in_our_archive`, `meeting_source_map`, `openpublica_youtube_mirror`, and `mo.video_id`, and line 140 (`(o.player = 'youtube' and a.player <> 'youtube')`) prevents `'openpublica:'` from beating YouTube IDs starting with `p`–`z` lexicographically. Unit-tested with `zkeep000001` vs `openpublica:opdup01`.
- **Clean URL & routing safety:** `isSafeMediaUrl` (`web_app/src/components/reels/fileReelPlayer.ts:6`) restricts `<video src>` to `http:` and `https:` only; `reelFromClip` (`web_app/src/utils/reels.ts:60-71`) also rejects unroutable `meetingUrl` values (e.g., empty `'openpublica:'`). `ReelStill`, `ReelsStrip`, and `MomentRow` skip `i.ytimg.com` requests for `file` clips.
- **`origin/main` features preserved:** `#5763` decisions-first order, `#5781` town-first order, `#5788` single Play button, and `!isFile` gating for `ClipCaptions`.
- **Nightly pipeline verified:** `meeting_openpublica` and `openpublica_youtube_mirror` are rebuilt nightly by `packages/hosting/src/hosting/openpublica_nightly_build.py`, and `meeting_source_map` runs before `int_topic_busiest_minute` (`tests/test_topic_nightly_4582.py:92`).
- **Query guard correctness:** `CASE WHEN c.event_decision_id IS NOT NULL` in `api/routes/reels.py` and `c.event_decision_id IS NOT NULL` in `THEME_JOIN` / `reel_map.py`, plus `c.player = 'youtube'` in `reel.sql`.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

1. **`web_app/src/components/reels/FileReelPlayer.tsx:73-220` & `FileReelPlayer.test.tsx` — no automated tests for runtime playback handlers**
   - `FileReelPlayer.test.tsx` runs under `@vitest-environment node` and tests pure helpers and SSR markup only; DOM handlers (`handleLoadedMetadata`, `handleTimeUpdate`, `handlePlay`, `startPlayback`, `handlePause`, `handleError`/Retry, imperative handle) aren't unit-tested.
2. **`api/reel_search.py:107,110` — no regression test for skipping `_filter` on topic clips**
   - Add a focused test exercising mixed `decision` + `topic` clips through `search_clips` confirming `_filter` is skipped for `kind == "topic"` while `is_match`, `is_unsafe`, and `decision` redaction still run.

### 🔵 Nits / suggestions (Minor)

1. `int_reel_topic_clip.sql:92-95`: normalize `''` via `nullif(btrim(...), '')` before `coalesce(l.event_title, mo.title, '')`.
2. `api/routes/reels.py:156`: `ta.topics::text` matches JSON keys `"slug"`/`"name"` in SQL pre-filter (Python `search_clips` still rejects false positives).
3. `int_topic_busiest_minute.sql:81-89` vs `int_reel_topic_clip.sql:119-122`: `mo.video_id` check runs downstream in `int_reel_topic_clip`.
4. `int_topic_busiest_minute.sql:140`: empty JSON array `'[]'::jsonb` would not trigger `d.segments is null` fallback.
5. `reel.sql:13-23`: 14 total indexes (including PK) — tiny overhead at ~24k rows, worth pruning if table grows much larger.
6. `fileReelPlayer.ts:6-13`: reject URL userinfo (`!u.username && !u.password`) and consider preferring `https:`.
7. `meetingHref.ts:26-28`: pre-existing omission of `?t=` on `openpublica:` links.
8. `SaidInClip.tsx:15` / `api/routes/meetings.py:78-91`: Open Publica fallback to `stg_openpublica__transcript` tracked in `#5801`.

## Verdict

**approve-with-nits** — no 🔴 Blocking issues found. Wait for `Backend Tests (Python)` on `5fbd0dd33` to finish green before merging.
