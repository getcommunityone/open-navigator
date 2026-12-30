---
pr: 5674
branch: fix/5671-summary-label
title: 'fix(web_app): summaries are labelled "Summary", and Details says how a page was written'
author: jcbowyer
reviewed_at: 2026-12-30
reviewer: claude
head_sha: 5cd29040665b4671040fe8189490d2c08fe97cff
verdict: approve
---

## Summary

The owner asked for the label "Summary" in place of "AI summary", and for "Written by an AI." to come off the decision page because Details is enough. The change is words and the names of two constants and one component. Nothing is served or stored differently.

## Scope of Change

- `HeadlineSummary.tsx`: `SUMMARY_LABEL`, `SUMMARY_TOOLTIP` and `SummaryLabel` replace the `AI_` names. Every use is updated; the type check would fail on a missed one.
- Reels, the quote card, Open Publica's panel and page, and the meeting comparison page: the same word.
- `DecisionDetail.tsx`: the note keeps "Check the recording", Details and Report a mistake.
- Seven docs pages.

## CI Status

Read on the pull request before merging.

## Findings

🔴 Blocking: none.

🟡 Should fix: none.

🔵 Nits:

- A few sentences still say "our AI summary" where they explain the comparison of the minutes with the recording ("A difference between the minutes and our AI summary, not a finding about anyone"). They are explanations, not labels, so they stay.
- "Details" is now the only place on a decision page that says how the text was made. A reader who never opens it isn't told. That is the owner's choice.

## Neutrality and privacy

No claim about a place, a person or a measure changes. No personal data is involved.

## Verification

- 11 test files, 280 passed, 0 failed; `npx tsc --noEmit` clean.
- Read on the local site at `/decisions/d5aed7ba7fbdfba719087e535cf1042e` and `/jurisdiction/tuscaloosa_0177256`: neither "Written by an AI" nor "AI summary" is on the page.
