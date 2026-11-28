---
pr: 1504
branch: feat/1502-public-meeting-vendors
title: "feat(scrapers): read government meeting archives on the major vendors"
author: jcbowyer
reviewed_at: 2026-11-28
reviewer: coordinator
verdict: approve-with-nits
---

# PR Review: feat(scrapers): read government meeting archives on the major vendors

## Summary

This reads a government's own agendas, minutes, video and captions on the vendors named in `AGENTS.md` the same way as its YouTube channel. The HTTP client still identifies as `OpenNavigatorMeetingReader`, fetches a public-meeting host when Googlebot, Slurp, or msnbot may fetch the URL, and stops on a disallow that includes those engines or on a 403 or 429. Surveyed CivicClerk, Agenda Center, eScribe, Swagit, CivicWeb, IQM2, PrimeGov, NovusAGENDA, Cablecast, Municode, and Vimeo portals go into the existing bronze platform tables. The tests cover the Granicus robots case, the structured parsers, and the Vimeo date filter. Verdict is approve-with-nits. The nits are an untested stop-and-keep path and a duplicated platform list. This PR changes `AGENTS.md`, so it waits for the owner before merge.

## Scope of Change

- Files changed: 15 (+903 / -43)
- Areas touched: packages / web_docs / agents
- Commits: `517a7849` feat(scrapers): read government meeting archives on the major vendors
- Range reviewed: `origin/main..HEAD` (`74096c5c..517a7849`)

## CI Status

| Check | Status |
|---|---|
| Frontend Build | not reported yet (PR just opened) |
| Documentation Build | not reported yet |
| Backend Tests | not reported yet |
| API Types | not reported yet |

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: clean. Pre-commit secret and private-key hooks passed on the commit.
- Fabricated data: clean. No example counts or stand-in figures in a served path. Meeting rows come from the platform response.
- Personal data: clean. Vimeo raw JSON keeps the clip id and upload date. Portraits, play counts, and descriptions are not stored.
- Destructive data changes: clean. Upserts only. No deletes of warehouse tables or `data/cache/`.

## Strengths

- The robots exception is narrow: named hosts, search-engine allowance checked, our own user agent sent, 403 and 429 still stop.
- A blanket `Disallow: /` with no search-engine allow still blocks, and the existing test still expects that.
- Vimeo portals are keyed by account, showcase, or video, so every surveyed archive is not collapsed onto `vimeo.com`.
- The docs that stated the opposite (meeting-platform readers, citations, privacy, Florida coverage) are updated in the same commit.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

None.

### 🔵 Nits / suggestions (Minor)

- `packages/scrapers/src/scrapers/platforms/public_video.py`: a 403 on a later Vimeo page keeps the meetings already read. That path is not unit-tested. Verified by reading `read_portal` and `test_vimeo_archive_keeps_dated_videos_and_skips_junk`, which covers the date filter and junk URLs only. A fixture that raises `Blocked` on page 2 would lock the behavior.
- `packages/scrapers/src/scrapers/platforms/discover.py` `load_survey_rows`: the platform list is a SQL literal, separate from `public_portals.READABLE` and `public_video.READABLE`. Verified by reading both. A new platform has to be added in two places.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first, four parts | Pass | Closes #1502. Dated note on #546. #636 left open. |
| Branch name | Pass | `feat/1502-public-meeting-vendors` |
| Conventional commit | Pass | |
| Docs with the change | Pass | Privacy, citations, Florida coverage, meeting-platform readers |
| No new `scripts/` file | Pass | Package modules |
| Public meeting exception | Pass | Matches the owner direction in `AGENTS.md` |
| No login, no spoofed user agent | Pass | |
| Agent-rule change waits for the owner | Pass | Not merged |

## Test Coverage

`pytest packages/scrapers/tests/test_platforms.py`: 23 passed. Covers Granicus search-engine robots, a full disallow, CivicClerk, Agenda Center, eScribe, Swagit, and Vimeo key and date filtering. Live portal reads from 2026-11-28 are not part of the test suite. IQM2's timeout is #1503.

## Verdict

approve-with-nits. Nothing blocks. Do not merge until the owner says so: this PR changes `AGENTS.md`.
