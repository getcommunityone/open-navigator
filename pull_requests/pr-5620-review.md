---
pr: 5620
branch: fix/5574-common-word-surnames
title: "fix(privacy): residents called Hall, Lane, Mills, Day or Long are shown as First L. (#5574)"
author: jcbowyer
reviewed_at: 2026-12-29
reviewer: claude
head_sha: 53558a381
verdict: approve-with-nits
---

# PR Review: surnames that are also common words

## Summary

A resident called Hall, Lane, Mills, Day or Long is shown as "First L.", like everyone else, and places with those words stay whole. This is the
third round: two independent readers found 30 and then 9 faults, and an engineer fixed the important ones each time.

## Scope of Change

`packages/core-lib/src/core_lib/privacy/names.py`, its tests, and one page of docs. No route, table or field changes.

## CI Status

Runs on the commit that adds this file. It is merged only when green.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None left. The last reader found two and fixed them, with tests: "thank you miss hall" in captions, and first names written as two initials
("AJ Hall").

### 🔵 Nit (Minor)

- About 20 people in 15,000 summaries with a mostly-places surname and no sign of a person stay in full. `main` shows them too.
- A few towns are shortened when they "ask" or "say" something ("Moses Lake asked"): 230 of 752,114 test sentences.
- Text packed with these names is up to 4 times slower than before. Real text is not.
- `_word_surname` is long and could be split into the four steps the docs describe.
- A student who sits on a school board is still named, with any surname: #5619, older than this change.

## Neutrality, privacy and content safety

- No name that `main` hides is shown: 0 in 94,321 local texts, 0 in a wider 362,003, 0 in 4,429 school-board lines and 0 in 42,336 made-up ones.
- Tests, docs and this file use made-up names only.

## Verification

- 1,079 privacy and dependent tests passed. One time-limited test failed while the machine was overloaded and passed when run alone.
- All 370 newly shortened phrases in the first set were read (368 are people), and a random 300 of the wider set (290 are).
- The filter was run on 68,374 place names, each in 11 sentences.
