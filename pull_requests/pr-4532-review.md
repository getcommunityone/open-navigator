---
pr: 4532
branch: chore/3116-quote-name-filter-rates
title: "chore(dbt): measure the quote name filter and allow topic acronyms it held back (#3116)"
author: jcbowyer
reviewed_at: 2026-12-18
reviewer: claude-opus-5-5 (/pr-review)
head_sha: 5a270ea31d884500193449fdf9d04416d5595d35
verdict: approve
---

# PR Review: quote name filter rates (#3116)

## Summary

Measures the #3085 filter on real Pass 2 sides and adds 26 words to `mr_civic_words()`: topic acronyms, a few civic
nouns and sentence openers said before a comma. Held back goes from 155 to 121 of 1,321 sides.

## Checks

- Fixture tests pass (name filter, turn filter, turn phrase: PASS=20), including a new case where an acronym sits beside
  a full name and the quote is still held.
- Each added word was checked against the list's rule: none is a given name or a surname. Words that are also surnames
  (Main, Major, Will, Wilson, Kimball, Crest, Right) were seen in the held quotes and left out on purpose.
- The rate was measured read-only from a compiled copy of the model; no table was rebuilt from the branch.

## Rules

Privacy (AGENTS.md): the allowlist rule is unchanged and stays strict. A full name in one run or chain is still held,
since an added word only makes that word safe and never clears a capitalised word beside it. No quote text appears in
the issue, PR or docs, only counts and the added words.

## Nits

None.
