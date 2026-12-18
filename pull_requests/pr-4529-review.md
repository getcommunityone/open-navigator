---
pr: 4529
branch: fix/4522-outcome-polarity-negation
title: "fix(dbt): civic_outcome_polarity reads \"disapproved\" and \"not accepted\" as refused (#4522)"
author: jcbowyer
reviewed_at: 2026-12-18
reviewer: claude-opus-5-5 (/pr-review)
head_sha: 548250f4622230121b7662a4f24ee1c4975d757b
verdict: approve-with-nits
---

# PR Review: civic_outcome_polarity negations (#4522)

## Summary

The macro now checks negated approvals before approval, treats mixed and no-vote outcomes as 0, ignores
recommendations, and anchors refusal words at a word start. A singular test pins 23 real outcome wordings. The one
non-protected model that uses the macro (`int_civic__item_signals`) was rebuilt, and the change count (68 of 12,532) is
reported, as the issue asks.

## Checks

- The new test passes. Under the old macro it fails on "Disapproved", "Not accepted" and "Failed to pass motion", which
  all read +1 there.
- Before and after polarity compared per `event_decision_id` on the local warehouse.

## Rules

- No served column is renamed and no contract changes. No `protected_after_drop` model was rebuilt.
- No fabricated data: the test's strings are outcome wordings, not figures.

## Nits

- The issue's "models using it are rebuilt" holds only for `int_civic__item_signals`. The protected downstream tables
  refresh on their next owner-run build (#4523).
- A regex on free text will keep missing some wordings. The test is the place to add each new one.
