---
pr: 4434
branch: feat/4425-wikidata-nicknames-all
title: "feat(places): show every Wikidata nickname, and find a town by its nickname in search (#4425)"
author: jcbowyer
reviewed_at: 2026-12-17
reviewer: coordinator
head_sha: 69016b63c13fcfc762a844c601cf78ca6048df4e
verdict: approve-with-nits
---

# PR Review: feat(places): show every Wikidata nickname, and find a town by its nickname in search (#4425)

## Summary
Every Wikidata nickname now shows with no approval (owner, 2026-12-17), a hide list takes one down, and place search matches a town's nicknames.

## Scans
- Secrets: none.
- Fabricated data: none. Every nickname comes from Wikidata and links to its item; nothing is generated. Test rows stay in tests.
- Personal data: none. Nicknames describe places.
- Destructive data changes: none. `place_nickname` is rebuilt as a table, as before; the new seed is empty.

## Findings
- 🟡 Wikidata nicknames now show without a person reading them, and some may be jokes or insults. That is the owner's decision; `place_nickname_hidden` takes one down, and the docs say how.
- 🟢 Nit: "frisco" lists the towns named Frisco before San Francisco, since a name match scores higher than a nickname. That's the right order.
- 🟢 Nit: the first searches right after the dbt build timed out while dbt published its views; a minute later every search answered in about 25 ms.

## Test Coverage
- dbt: built locally (PASS=36): 5 places, Los Angeles with all 3 nicknames and "City of Angels" shown; unique, not-null and FK tests on the mart; seed column tests.
- API: nickname matching only when the table is served and there are words; both union branches carry the nickname column; the result says "Also called"; the served check isn't repeated within 5 minutes. Live: "magic city" finds Birmingham and "tinseltown" Los Angeles.

## Scope of Change

- 15 files changed, 369 insertions(+), 65 deletions(-)
- Areas touched: api, dbt_project, tests, web_docs
- Range reviewed: `origin/main...69016b63c`

## CI Status

The required checks must be green on the final commit before merge.

## Verdict

approve-with-nits. Merge when the required checks are green.
