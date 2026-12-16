---
pr: 3874
issue: 3239
verdict: approve
---

# PR #3874 review

Reviewed against `.claude/review-rubric.md`.

- **Issue and branch:** `feat/3239-obituary-tables`, `Refs #3239` (the AGENTS.md bullet is left for the owner, so the issue stays open); the issue has all four parts and the Attributes table, repeated in the PR.
- **Scans:** no secrets (the API key is generated at request time and only hashed), no fabricated data, no dbt change, nothing served publicly yet.
- **Privacy (AGENTS.md):** `submitted_text` and `submitter_email` are stored but never served (no public route reads them; `submitted_text` is a deferred column). Both tables are runtime-owned (sync), outside the data-version hash, and revoked from `public_reader` in migration 119. The doc records the owner's 11 Dec decision.
- **Correctness:**
  - The contract's columns, PKs, FK and CHECKs match #3239; `Uuid` and JSON-with-JSONB-variant keep the SQLite route tests and Postgres DDL both working.
  - `rights_confirmed = true` rejects false; the column is NOT NULL, so null is rejected too.
  - Migration 119 stays idempotent (`to_regclass` guard) and is not applied by this PR.
  - The route is registered in both `api/main.py` and `api/app.py`, like application links.
- **Verification:** 11 new tests pass; `pytest tests` 2926 passed locally; ruff clean on the new files.
- **Docs:** `obituary-privacy.md` keeps the #3240 redaction sections and adds the #3239 sections.

## Nits
- `B008` (`Depends` in defaults) matches every other route in `api/routes/`.

No blocking findings.
