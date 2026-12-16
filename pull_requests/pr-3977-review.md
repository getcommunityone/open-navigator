---
pr: 3977
branch: feat/3933-openpublica-sides-on-map
title: "feat(topics): show Open Publica residents' sides on the Entertainment questions (#3933)"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: coordinator (the same session that wrote the change)
verdict: approve-with-nits
---

# PR Review: feat(topics): show Open Publica residents' sides on the Entertainment questions (#3933)

## Summary

Counts the sides read from Open Publica's resident comments on the topic map, and credits Open Publica wherever they
are part of the numbers. Approve with nits.

## Scope of Change

- Areas touched: dbt marts, API, home page, packages (llm), web_docs
- Range reviewed: `origin/main..140d65d2e`

## CI Status

| Check | Status |
|---|---|
| Required checks | read on the head commit before merge |

## Scans (secrets, fabricated data, personal data, destructive data changes)

- **Secrets:** clean.
- **Fabricated data:** clean. Every count comes from a stored answer, and a place with no side says so.
- **Personal data:** the new gold table has no name, comment text or evidence. School board meetings are left out.
- **Destructive changes:** none. One new table; `topic_place_reading` keeps its columns and grain.

## Strengths

- A meeting we read in full is left out, so it isn't counted twice. A database test covers it.
- Every topic other than Entertainment has the same counts before and after the build.
- The page stops saying "We've listened to" meetings where only a summary was read.
- An older copy of the data without `speakers_source` still answers.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

None.

### 🔵 Nits / suggestions (Minor)

- About 1 side in 12 in the hand check shouldn't count (5 of 60). The ⓘ says some may be wrong, and the docs list the
  weak spots.
- A place with full reads and Open Publica comments that took no side is marked `reads`, so its ⓘ doesn't credit Open
  Publica for the meetings it added to the total.
- A warehouse where the reader has never run has no bronze table, so this build fails there until the reader runs once.
- `api.types.ts` was behind `main`, so its diff holds other routes too.
