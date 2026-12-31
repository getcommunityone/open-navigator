---
pr: 5799
branch: feat/5796-place-news-picks
title: "feat(news): a town's own paper and a news video added by hand show on its page (#5796)"
author: jcbowyer
reviewed_at: 2026-12-30
reviewer: claude-code
head_sha: e2fda2b11
verdict: approve-with-nits
---

# PR Review: feat(news): a town's own paper and a news video added by hand show on its page (#5796)

## Summary

Ties Village Living's own feed to Mountain Brook, AL, and adds a command that puts one story or video on one town's page.
Read in full by the agent that wrote it; no second reviewer.

## Scope of Change

- `ingestion/news/add_place_story.py`, `stg_news_item__place_pick`, `place_local_news`, `api/routes/news.py`.
- Seeds and the nightly lists for Village Living.
- `news_gate`, both copies: a town's name directly before "zoning" or "school board" is a place.

## Rules checked

- **Content safety:** a story added by hand passes the same words filter; a unit test proves an unsafe one is left out.
- **Privacy:** it passes the same name gate, in dbt and again in the API. The gate change needs the town's full name and one
  of the listed words right after it. "Jackson Smith" and "Jackson School teacher" are still withheld (tests).
- **YouTube:** only through the VPN guard, checked before each request. Two requests a video.
- **Other sites:** robots.txt first; stops at 403, 429 or a bot check.
- **No fabricated data:** a page that doesn't say its headline or date is refused.

## Tests

- 171 reader, command, API and nightly tests, 814 privacy tests and 2 on a private Postgres passed. `dbt build` of the two
  town news models: 31 passed.
- Seen on the local app for Mountain Brook, AL, desktop and phone.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None.

### 🔵 Nit (Minor)

- "Recent local news" can show a story up to a year old when a person added it. Its date is shown.

## Verdict

**approve-with-nits**
