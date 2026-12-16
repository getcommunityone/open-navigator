---
pr: 4036
branch: feat/4029-health-question-sides
title: "feat(topics): show Open Publica residents' sides on the health care questions, fluoride included"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: Claude Opus 5.5 (the author session, which also read the comments)
verdict: approve-with-nits
---

# PR Review: Open Publica residents' sides on the health care questions

## Summary
Adds a free way to read Open Publica comments (`--export`, `--answers`) with the paid reader's checks, uses it for the
five health care questions, and stops the headline claiming agreement that comment counts can't prove.

## Scope of Change
- Areas touched: packages/llm (reader, tests), web_app (home headline, a test), dbt_project (two descriptions), web_docs

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data: clean. Each side needs words found in the warehouse's own comment text; 120 of 120 passed.
- Personal data: clean. The export is redacted, skips possible minors and school boards, and stays in `data/cache`.
  The served table has no name, text or evidence.
- Destructive: clean. Inserts only, `ON CONFLICT DO NOTHING`.

## Checks run
- 22 reader tests, 481 home page tests, type check, dbt build 29 of 29.
- Before and after counts of `topic_place_reading`: only topic 100144 changed.
- Browser: five questions in the menu, and fluoride colours the map.

## Findings
- Blocking: none.
- Nits:
  - No second reader has checked the 542 answers, and the author of this review read them.
  - The side row still says "Residents who took a side" over counts that include comments. Its ⓘ now says a comment
    counts once even where it sums up many speakers.
  - The headline change also applies to Entertainment, which uses the same source.
