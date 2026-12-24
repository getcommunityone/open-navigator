---
pr: 5297
branch: fix/5294-news-headlines-own-page
title: "fix(web_app): news headlines open our story page, with both source links"
author: jcbowyer
reviewed_at: 2026-12-24
reviewer: coordinator
head_sha: 2ef2663c362ab086c69413a7e1982ea7d7429dba
verdict: approve-with-nits
---

# PR Review: fix(web_app): news headlines open our story page, with both source links

## Summary

Headlines in `PlaceNewsList` and `NewsBlock` now open `/news/:id` in the same tab, and the story page says the
archive link is the publisher's saved homepage. It works: on the local warehouse the detail handler returned a story
for every id in `news_story` (521) and `place_local_news` (20), with no 404 or 500. One weakness in the existing
detail route would break these links wherever `place_local_news` is missing. It doesn't affect readers today, so it
doesn't block.

## Scope of Change

- Files changed: 10 (excluding the review file)
- Areas touched: web_app, web_docs
- Commits: `2ef2663c3` fix(web_app): news headlines open our story page, with both source links
- Range reviewed: `d795175dc..2ef2663c3`

## CI Status

| Check | Status |
|---|---|
| Frontend Build | pass |
| Documentation Build | pass |
| API Types | pass |
| Backend Tests | skipped (no backend change) |
| PR conventions, CodeQL, Trusted author | pass |

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: clean.
- Fabricated data: clean.
- Personal data: nothing added. See the second Should fix item for an existing gap on the page these links open.
- Destructive data changes: none.

## Strengths

- Both id kinds the lists serve resolve on the detail route (checked by calling the handler on every local id).
- The pasted-story search link stays separate and labelled, and the story page's button says "Search for headline".
- Tests assert both that the headline goes to `/news/:id` and that it no longer goes to the publisher.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

Both are in `api/routes/news.py`, which this PR doesn't change. Each needs its own issue if not fixed here.

1. **Every `news_story` headline 404s where `place_local_news` is missing** (`_NEWS_DETAIL_FROM_STORY_SQL`,
   lines 369-385, and `get_news_detail`). The story query joins `place_local_news` for the archive link and author.
   If that table is absent, the whole query raises `UndefinedTableError`, the handler falls back to the local query,
   which fails the same way, and the page says "News story not found." The list route allows for this state
   ("not published here yet (#4916): the other stories still serve"), so the list would show headlines whose pages
   all fail. Reproduced by pointing the two detail queries at an absent table name: a valid `news_story` id returned
   404. Today `GET https://www.communityone.com/api/news` itself returns 404, so no reader is affected there, but
   publish `place_local_news` together with `news_story`, or fix first: on `UndefinedTableError`, rerun the story
   query without the join.
2. **The story page skips the serving-time name gate** (existing since #5046). `get_news_detail` doesn't call
   `apply_gates` / `passes_name_gate`, so a headline the lists withhold is still served to anyone with its id. On the
   local warehouse 3 `news_story` rows are withheld by the gate, and the detail handler serves all of the 84 rows the
   gate or de-duplication leaves out. This PR links only ids that passed the gate, so it doesn't widen what can be
   found from a list. The fix is to run the same gate in the detail route and return 404.

### 🔵 Nits / suggestions (Minor)

- `web_app/src/pages/NewsDetail.test.ts` checks the page by reading its source text, so it can't show that the label
  renders. The PR says why.
- `PlaceNewsList.tsx` line 3: the header comment line is much longer than the lines around it.
- Going back from a story page to a town's front page resets the news pager to page 1 (`LatestNews` keeps the page in
  component state), which readers will notice more now that headlines open in the same tab.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | yes | #5294, `Closes`, under CIV-6.2 |
| Conventional Commits | yes | |
| No fabricated data | yes | |
| Headlines open our own pages (#4912) | yes | For the two lists in the issue |
| Neutral line | yes | `NewsDetail` shows `NeutralLineNote` |
| Docs | yes | `guides/data-stories.md`, `data-sources/internet-archive-local-news.md` |
| Tests | yes | List behaviour is covered; page label checked in source |

## Test Coverage

Run locally in the worktree:

- `vitest run PlaceNewsList NewsBlock NewsDetail pages/town DataStory TopicStory HomeOutcomes`: 13 files, 212 tests
  passed.
- `npx tsc --noEmit`: clean.
- Detail handler over every local `news_story` and `place_local_news` id: all returned.

Not checked: the pages in a browser.

## Verdict

**approve-with-nits.** Nothing has to change in this PR before merge. The two Should fix items are in the existing
detail route; the first should be fixed before news is published to production.
