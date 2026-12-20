---
pr: 5003
branch: chore/619-wrap-contracted-models
title: "chore(dbt): wrap meeting_document and civic_jurisdiction as contracted dbt models (#619)"
author: jcbowyer
reviewed_at: 2026-12-20
reviewer: coordinator
verdict: approve-with-nits
---

# PR Review: chore(dbt): wrap meeting_document and civic_jurisdiction as contracted dbt models (#619)

## Summary
The two served loader tables become contracted dbt marts with ODCS files. Grain and public column names stay the same. The meeting-document loader writes bronze; a pre-hook copies existing gold rows into bronze and attaches the primary key `CREATE TABLE AS` would omit. `python -m models.odcs --check` passes with only `event_document_lexicon` and `grants_workforce_keyword` still uncontracted, which this issue did not name. Verdict: approve-with-nits.

## Scope of Change
- Files changed: 13 (+714 / -23) plus the bootstrap follow-up
- Areas touched: dbt_project / packages / web_docs
- Commits:
  - 31d4d7257 chore(dbt): wrap meeting_document and civic_jurisdiction as contracted models
  - 88143f361 fix(dbt): keep bronze keys and gold rows when wrapping served loader tables
- Range reviewed: `5191e7028..HEAD`

## CI Status
| Check | Status |
|---|---|
| Frontend Build | pending at review time |
| Documentation Build | pending at review time |
| Backend Tests | pending at review time |
| API Types | pending at review time |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean
- Fabricated data: clean
- Personal data: clean
- Destructive data changes: clean. The bootstrap copies gold into bronze and never drops a table. `guard_no_shrink` is on both marts.

## Strengths
- Contracts match the live gold columns and keys, including the composite `meeting_document` key and unique `civic_jurisdiction.id`.
- The wrap does not add public columns (`cases` stays in bronze only).
- ODCS `--check` and the new tests cover the contract presence and the bronze loader target.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
None remaining. The first commit's `CREATE TABLE AS` left bronze without a primary key; 88143f361 adds the key and backfills gold rows bronze lacks.

### 🔵 Nits / suggestions (Minor)
- `hosting.neon.migrate` still writes `civic_jurisdiction` on Neon. Warehouse serving now goes through the dbt mart; the Neon migrate path can follow later.
- `dbt run` of these two models was not executed against the shared local warehouse, so other sessions keep the current gold tables until a normal rebuild.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | yes | Closes #619; issue has the four parts |
| Conventional Commits | yes | |
| dbt for transformations | yes | marts read bronze sources |
| Keys | yes | PK declared on both served models |
| Docs | yes | data-contracts.md updated |
| Tests | yes | odcs tests and loader bronze test |
| New Python in packages | yes | loader change stays in packages/llm |

## Test Coverage
- `pytest packages/datamodels/tests/test_odcs.py packages/llm/tests/test_meeting_document_bronze_load_619.py`: 34 passed
- `python -m models.odcs --check`: 223 contracts current
- `dbt parse`, `dbt compile --select meeting_document civic_jurisdiction`, `dbt ls` of dependents
- `web_docs` `npm run build` succeeded
- Shared warehouse `dbt run` not executed

## Verdict
approve-with-nits
