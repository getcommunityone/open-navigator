---
pr: 5227
branch: feat/2536-primary-governing-body
title: "feat(dbt): give every government one main governing body, and say where its name comes from"
author: jcbowyer
reviewed_at: 2026-12-24
reviewer: Claude Opus 5.6
head_sha: c1b05463096970dbf973dbbe6237a4a104208265
verdict: approve-with-nits
---

# Review of #5227

## 🔴 Blocking

None.

## What was checked

- **Data rules:** SQL only in dbt; explicit primary key and foreign key kept; `name_source` is not null with accepted values; the contract file is regenerated.
- **No made-up data:** a place with no government gets no body. A name we can't confirm is `default`, unseen bodies are never listed, and a shown default says it isn't confirmed. Names that vary in a state are neutral labels.
- **Local build:** 77 of 77 steps passed. 52,430 governments have exactly one main body. No old `governing_body` row was lost, and `meeting_body` (168,253) and `body_membership` (36,038) are unchanged in size, with their foreign keys in place.
- **API on real data:** Tuscaloosa, AL `observed`; Louise, MS "Board of Aldermen" `source`; Mathis ISD "Board of Trustees" `source`.
- **Older served copies:** `name_source` is read through `to_jsonb`, so a copy without the column answers null.
- **Tests:** 154 Python and 30 page tests passed; type check clean.

## Nits

- The Census report's usual name has exceptions (first-class Pennsylvania townships, Nebraska counties with supervisors). The docs say so, and those names are never shown as confirmed.
- CivicPatch-named bodies now count in `coverage_daily`: 14,667 bodies have a source, up from 13,534.
- `api.types.ts` also picks up the claim routes missed in #5115.
