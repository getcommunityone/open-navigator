---
pr: 1595
branch: feat/1128-crime-topic-docs
title: "feat(topics): crime and safety topic docs and home tile copy"
author: jcbowyer
reviewed_at: 2026-11-30
reviewer: frontend-specialist subagent (read-only) and coordinator
verdict: approve-with-nits
---

# PR Review: feat(topics): crime and safety topic docs and home tile copy

## Summary
This PR ports the unlanded half of the #1128 branch (2d67953e): the crime and safety topics page, a catalog row, and the
copy and icons for the nine topics' home tiles. The seed rows landed earlier, with #1493. The hard-coded tile list from
the old branch no longer fits main's catalog-driven strip (#1133), so the PR adds `LIVE_TOPIC_DECOR`. It gives a
topic a blurb and a group only once that topic has meetings, and it keeps grouped tiles next to each other. The
sort/group logic is correct, and a topic with no meetings gets no tile. The doc figures match the warehouse.
Verdict: approve-with-nits.

## Scope of Change
- Files changed: 7
- Areas touched: web_app, web_docs
- Commits: d3e97c8f feat(topics): crime and safety topic docs and home tile copy
- Range reviewed: `origin/main...feat/1128-crime-topic-docs`

## CI Status
| Check | Status |
|---|---|
| Frontend Build | read at merge time |
| Documentation Build | read at merge time |
| Backend Tests | read at merge time |
| API Types | read at merge time |
| PR conventions | pass |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** clean.
- **Fabricated data:** clean. The coordinator re-ran the meeting and state counts in the doc table on 2026-11-30 against
  `gold.topic_transcript_link` (`count(distinct video_id)` and `count(distinct state_code)` per `topic_id`). They match
  exactly. Per #1133, served tiles show a blurb or a caption read from the API, and no number is hard-coded.
- **Personal data:** clean. The doc's privacy section says topics tag meetings, never people, and that no minor is named.
- **Destructive data changes:** none.

## Strengths
- Tiles stay honest: `isLiveTopic` (meeting_count > 0) gates `LIVE_TOPIC_DECOR`, so no "coming soon" crime tile appears where no data backs it.
- The PR fixes stale "on main their seed rows wait" lines in two other development pages.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- The issue asks for tiles "in a 'Crime and safety' group". The tiles sort together, but the strip has no group heading. The doc says so plainly. A heading would be a UI change to the strip, and it can follow if the owner wants one.
- The per-keyword counts given in the dropped-keyword notes (for example "police" alone, 73,585) are from the original hand check and were not re-run. Only the table was re-verified.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | yes | #1128, `Closes #1128` |
| Conventional Commits | yes | co-author trailer present |
| No fabricated data | yes | table re-verified against the warehouse |
| Docs | yes | kebab-case, frontmatter, under `web_docs/docs/development/` |
| Match evidence on filtered tiles | yes | unchanged: stories quote the `ts_headline` passage |
| Tests | yes | new `buildTiles` test: blurb, grouping, no tile without meetings |

## Test Coverage
Run locally: `npx vitest run src/utils/topicStories.test.ts` (12 passed) and `npx tsc --noEmit` (clean).

## Verdict
approve-with-nits. Nothing has to change before merge.
