---
pr: 3881
branch: feat/2107-framing-leg1
title: "feat(llm): Leg 1 external-framing report logic (vocabulary and coverage, no model)"
author: claude (cloud worker 4, round 3)
reviewed_at: 2026-12-15
reviewer: claude (self-review against the rubric and the design page)
verdict: approve
---

# PR Review: feat(llm): Leg 1 external-framing report logic

## Summary

Refs #2107. The PR adds pure functions for Leg 1 of `proposition-external-framing-design.md` (vocabulary and
coverage from on-topic items, no model), with tests and a "Built" note on the design page. There is no run, no
database, no paid call and no served change. It isn't an owner-only merge.

## Scans

- **Secrets:** none.
- **Fabricated data:** none. Every count comes from the items passed in, and shares are null with no items.
- **Personal data:** none. The functions read titles and snippets only, never authors. Quotes stay internal, as the
  design requires.
- **Destructive changes:** none.

## Findings

### 🔴 Blocking
None.

### 🟡 Should fix
None.

Checked:
- It reuses `keyword_pattern`, so "on-topic" means what it means for meetings.
- Policy verbs are dropped from key words, so coverage measures the subject, not the direction (the design's "verb
  phrase or its synonyms" is approximated by stems).
- The phrase threshold of 2 items keeps one-off headlines out.

## Nits
- The stemmer is crude ("houses" and "housed" share "hous"). That is fine for counting. The runner's report should
  show the phrase itself, never the stem.
- Coverage needs every key word. For a long verb phrase (five key words) it will read low. The runner can report the
  key words beside the share so the owner can judge.

## Checks
- `pytest packages/llm/tests/test_external_framing_2107.py`: 7 passed.
- Ruff is clean.
