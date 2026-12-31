---
pr: 5857
issue: 5825
branch: feat/5825-community-place-search
title: "feat(search): a community with no town government (Buhl, Alabama) opens its county's page"
author: jcbowyer
reviewed_at: 2026-12-31
reviewer: claude-code
head_sha: f809d1c74b9a9691a2726195ef0f295fa5fb6ffc
verdict: approve-with-nits
---

# PR 5857: a community with no town government opens its county's page

## Summary
"buhl al" found nothing useful, because Buhl, Alabama has a post office but no government of its own. A new table holds 4,218 such names with the government their people live under, and the search offers them.

## Scope of Change
Two dbt models and one macro, `GET /api/lookup/community`, the search box and results page, contracts, web types and `zip-lookup-by-boundary.md`.

## Findings
### 🔴 Blocking
None.
### 🟡 Should fix
None.
### 🔵 Nits
- A community whose people are split between governments (none holds 95%) is left out, so typing its name still finds nothing. The docs page says so.
- The results page asks for towns on every nationwide search with letters in it. The search box already asked for the same words, and the answer is cached for five minutes.

## Rules checked
- Data: primary key, foreign key to `jurisdictions`, and types are declared. The table is built locally and its 5 data and unit tests pass. No name or share is guessed.
- Scope label: the button says whose page it opens before the reader presses it ("Community in Tuscaloosa County, Alabama").
- No private data: post office names and governments only.
- Checked locally: "buhl", "buhl al", "buhl, al" and "buhl alabama" return Tuscaloosa County. Phone and computer pictures looked at. 27 Python and 21 web tests pass in the related files.
