---
pr: 3690
branch: fix/2644-chain-meeting-count
title: "fix(stories): count the chain's meetings the way the map does (#2644)"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: coordinator, against the rubric, AGENTS.md and CLAUDE.md
head_sha: 03e16554753f79c8078c5c0b7061389f15a89144
verdict: approve-with-nits
---

# PR Review: fix(stories): count the chain's meetings the way the map does (#2644)

## Summary

The What happened chain's Meetings figure and its one-line headline now use caption facts `meetings`, the same figure as the map. For data centers, `GET /api/topics/{topic}/outcomes` `steps.meetings` still counts `data_center_meeting_mention`, and the chain no longer prints that wider set. While caption facts are loading, the chain does not draw a meeting count. On the live API for Alabama the two figures are 73 and 109, and the page at `/stories/data-centers?state=AL&screen=outcomes` says 73 in the headline, the tab title and the Meetings step. Verdict is approve-with-nits.

## Scope of Change

- Files changed: 6 (+163 / -32)
- Areas touched: web_app, web_docs
- Commits: `03e165547` fix(stories): count the chain's meetings the way the map does (#2644)
- Range reviewed: `07a5c770e..03e165547`

## CI Status

| Check | Status |
|---|---|
| Frontend Build | pending on this commit when the review was written |
| Documentation Build | pending |
| Backend Tests | pending |
| API Types | pending |
| PR conventions | pending |

Merge waits until the required checks are green on the commit that contains this file.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: clean. No keys, tokens, cookies or credentialed URLs in the diff.
- Fabricated data: clean in served paths. The unit test uses 89 and 91 only as the issue's historical pair, inside `topicOutcomes.test.ts`. The page reads caption facts and the outcomes response. Alabama on the live API was 73 (caption) and 109 (outcomes meetings); the page shows 73.
- Personal data: clean. No new person fields.
- Privacy and data ethics: clean. No new quotes, names or enrichment.
- Destructive or bulky data: clean. No cache, warehouse or API change.

## Strengths

- The Meetings figure and the headline share one function, so the tab title cannot keep the wider count after the screen is corrected.
- A missing or failed caption figure does not fall back to `steps.meetings`.
- The note says when an example can be a meeting the map does not count, instead of hiding the difference.
- The home numbers card is untouched.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

None.

### 🔵 Nits / suggestions (Minor)

- `web_app/src/pages/DataStory.tsx` share-copy line that calls `chainHeadline` is one long statement. Splitting it would match the lines around it. Verified by reading the call. Not worth a follow-up issue.
- The Officials, bills and What's next steps still use the outcomes response, as the issue asked. A reader can take "voted or put it off in 36" as a share of the 73. The issue's own sentence keeps that second count. No change in this PR.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Pass | Branch `fix/2644-chain-meeting-count`. PR says `Closes #2644`. Issue has Problem, Done when, Contract, Read first, and a Jira line. |
| Conventional Commits | Pass | `fix(stories): … (#2644)` |
| No fabricated data | Pass | Served numbers come from caption facts and the outcomes response. |
| Home numbers card | Pass | `HomeOutcomesScroller` is not in the diff. |
| Docs | Pass | `web_docs/docs/guides/data-stories.md` names the Meetings figure. |
| Tests | Pass | `topicOutcomes.test.ts` covers 89 vs 91, a null figure, and a failed caption request. |
| API / dbt / packages | Pass | Not touched. |

## Test Coverage

- `vitest run src/utils/topicOutcomes.test.ts src/pages/TopicStory.test.tsx`: 9 passed.
- `tsc --noEmit` in `web_app`: exit 0.
- Browser, `http://127.0.0.1:5178/stories/data-centers?state=AL&screen=outcomes`: headline "In Alabama, data centers came up in 73 meetings; local bodies voted or put it off in 36." Meetings step `73`. The same page's other line says "A data center came up in 73 meetings in Alabama." Live outcomes `steps.meetings.count` for that scope was 109. The note says the Meetings figure is the same one as the map.

## Verdict

approve-with-nits. Nothing blocking. The nits stay in this file.
