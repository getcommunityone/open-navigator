---
pr: 4550
branch: feat/4366-quoted-name-search
title: "feat(search): a name in double quotes matches as a phrase (#4366)"
author: jcbowyer
reviewed_at: 2026-12-18
reviewer: claude-opus-5-5 (/pr-review)
head_sha: 27b6ce7793c2685ba14f20bfd861fb0d7069cf11
verdict: approve
---

# PR Review: quoted names match as a phrase (#4366, first slice)

## Summary

A quoted `q` on `/api/search` matches meetings, transcripts and meeting documents as a phrase, in lists and counts;
unquoted searches are unchanged.

## Checks

- 15 new tests and 154 existing search tests pass; no new lint findings in the touched route files.
- Phrase semantics checked on the local warehouse (366 vs 1,409 transcripts for "delta dental").

## Rules

- No new parameter, as the issue's contract says; counts use the same predicate as lists, so tab totals match.
- Values stay bound parameters; only the function name varies, chosen from a fixed pair.
- Privacy unchanged: the same serving tables and "First L." handling.
- Docs updated in the same PR.

## Nits

- None.
