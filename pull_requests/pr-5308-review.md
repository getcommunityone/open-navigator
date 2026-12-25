---
pr: 5308
issue: 5298
branch: fix/5298-news-detail-name-gate
title: "fix(api): the news story page runs the same gates as the news list"
author: jcbowyer
reviewed_at: 2026-12-25
reviewer: claude-code (nightly self-patch)
verdict: approve-with-nits
---

# PR Review: the news story page runs the same gates as the news list

## Summary
Closes #5298. `get_news_detail` now loads place names and the officials roster, as the list does, and answers 404 for a row that `apply_gates` withholds. This closes a privacy gap: a headline naming a private person could be read by id even though the list withheld it.

## Rubric
- Privacy: tightens a served path, and adds no exposure.
- The response shape is unchanged; a withheld story looks exactly like a missing one, so the response gives nothing away.
- Docs: `internet-archive-local-news.md` updated.

## Findings
### 🔴 Blocking
None.
### 🟡 Should fix
None in this diff. The route still answers 404 for every story where `place_local_news` isn't published. That's filed as #5309, outside this issue's Done when.
### 🔵 Nits
- `ensure_place_names` and `ensure_officials` now run on every detail call. Both are cached with a TTL, so this costs little.

## Tests
5 new detail tests (4 fail on main with 200 instead of 404). `pytest tests/test_api_news.py`: 65 passed.

## Verdict
approve-with-nits
