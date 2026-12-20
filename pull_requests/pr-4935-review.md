---
pr: 4935
branch: feat/4916-place-local-news
title: "feat(news): show each place's local news-site stories on its Local News tab (#4916)"
author: jcbowyer
reviewed_at: 2026-12-20
reviewer: coordinator (Claude Code, /create-pr flow)
verdict: approve-with-nits
---

# PR Review: feat(news): show each place's local news-site stories on its Local News tab (#4916)

## Summary

Adds `place_local_news`, a served mart with an enforced contract. It holds the stories from a place's own Internet
Archive news sites (#4896) whose headline names a local government body, action or public service, gated by the
same `news_gate` as `news_story`. `GET /api/news` with a place and no topic now merges these stories from the last
28 days. The Local News tab links each one to the Internet Archive's saved copy. On the test load, 4 stories pass:
Tuscaloosa 3, Atlanta 1. Approve with nits.

## Scope of Change

- Files: 15 (+787 / -16). Most of the additions are the regenerated `api.types.ts` and the generated contract.
- Areas: dbt_project (mart, staging, macro list, contracts), api, packages/hosting (sync list), web_app, web_docs.

## CI Status

See the PR checks. Locally:
- pytest `tests/test_api_news.py` plus `packages/hosting/tests`: 356 passed.
- dbt build of `place_local_news`: PASS.
- ODCS check: current.
- `tsc`: clean. vitest: 2 passed.

## Scans

- **Secrets:** none.
- **Fabricated data:** none. Headlines are the sites' own; `match_text` is a word in the headline. The only text
  change is that Patch's newsletter prefix "Patch AM:" is removed, as the model and the docs page say.
- **Personal data:** every served row passes `news_gate` in dbt and the private-name gate again in the API. The
  unit test runs the real gate macro with fixture word lists, and a first name drops the row. Nothing names a
  person.
- **Destructive data changes:** none. A new table, a new staging column and list entries; no table or column is
  removed.

## Rules

- **Show the match evidence:** `match_text` is marked in the headline (`title_marked`), as for topic stories.
- **Scope label:** unchanged. The stories appear only on the place they serve, never nationally.
- **Plain, measured words:** headlines are the newsroom's own, shown as headlines. No words of ours describe them.
- **Serving lists:** `place_local_news` is in `publish_public_serving` and in Neon `NON_SERVING` (local only until
  the owner publishes), so `test_publish_lists_4337` passes.
- **Docs with the change:** `internet-archive-local-news.md`, new section "Where it shows".

## Findings

### 🔴 Blocking

None.

### 🟡 Nits

- The name gate drops some plain civic headlines because a word is also a first name: "West Lake Avenue" ("lake")
  and "MARTA's new trains" ("marta"). The gate errs toward hiding a story, by design, and changing its word lists
  affects all news. Left as is.
- The word list is a heuristic. "Parks" or "board" can match a headline that isn't about government, and the marked
  word shows why the story is there.
- Big metro papers (AJC, Seattle Times, Rough Draft Atlanta) match no place yet, so their stories don't show. That
  will be measured after the full read.
- `api.types.ts` also picks up `/api/internet-archive-meetings`, which `main` had not regenerated since #4891 and
  #4903.
