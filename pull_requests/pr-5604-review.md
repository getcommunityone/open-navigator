---
pr: 5604
branch: fix/5603-excluded-news-sources
title: "fix(news): stories from a hate site are never served as news"
author: jcbowyer
reviewed_at: 2026-12-29
reviewer: claude
head_sha: bca0fcf7a01ce8ad486a8c4601d7731bf2eb896f
verdict: approve-with-nits
---

# PR Review: stories from a hate site are never served as news

## Summary

One news story we hold links to a white-nationalist website, and `/api/news` served it. The change adds a list of 25 websites that
are never served as news (hate sites, and the outlets of groups on one side of a question we cover) and applies it in every
route that serves news, and in the `news_story` model.

## Scope of Change

The shared gate `core_lib.privacy.news_gate`, two API routes (`news.py`, whose gates News search also uses, and
`place_public_safety.py`), a new seed with its schema entry, the `news_story` model, a table check, tests and two docs pages.
No response field changes.

## CI Status

The checks run on the commit that adds this file.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None.

### 🔵 Nit (Minor)

- The list is written twice (seed and Python), as the gate's other word lists are. A test fails when they differ.
- The list names well-known sites. A new or little-known hate site still has to be added by hand; the docs say how.

## Neutrality, privacy and content safety

- Safety: this closes a gap in "Content safety". No filter is removed.
- Neutrality: advocacy outlets are listed for both sides of each question. A test fails if a question has only one side.
- Privacy: no person's data is touched.

## Verification

- `tests/test_api_news.py`, `tests/test_api_search_news.py`, `tests/test_api_news_paste.py`: 100 passed.
- On the local warehouse, before and after: Georgia 9 stories to 8, firearms 2 to 0, data centers 275 and 275. The story's own
  page answers 404.
- The model's rule, run read-only on every row of `public.news_story`, matches exactly those two rows. On made-up cases it agrees
  with the Python rule (subdomain, port, capitals, pasted publisher name; not `notamren.com` or `amren.com.example.org`).
- After merging: seed `news_excluded_source`, then rebuild `news_story`.
