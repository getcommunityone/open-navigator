---
pr: 2188
issue: 2181
branch: feat/2181-cocalliance-conferences
reviewer: claude (agent /pr-review)
reviewed_at: 2026-12-06
verdict: approve-with-nits
---

# PR #2188 review

Reviewed against `.claude/review-rubric.md`.

- **Issue and branch:** `feat/2181-cocalliance-conferences`, `Closes #2181`; the issue has all four parts.
- **Scans:**
  - No secrets, no personal data: the rows are organizations' public events.
  - No warehouse deletes: new bronze table and new models only.
  - The test fixture is a 3 KB excerpt, not the whole page.
- **Scraping (AGENTS.md):**
  - The job sends one request a day and identifies as `open-navigator`.
  - It reads only the schema.org Event data.
  - A 403, 429 or other non-200 ends the run without a retry.
  - robots.txt (`Allow: /`, `use=reference`, `ai-train=no`) and the terms were checked and are recorded in `citations.md`.
- **Code:**
  - The module is in `packages/ingestion` and nothing goes under `scripts/`.
  - The transforms are in dbt only.
  - `conference` has a PK and a nullable FK to `jurisdictions`. `conference_topic_link` has a PK and FKs to both
    tables.
  - Geocoding uses our own jurisdictions only. The city-key macro handles "Boise City" and "(balance)" names, so 53 of
    53 rows with a city are matched.
  - ODCS contracts were regenerated.
- **Verification:** dbt tests 21/21 and the parser tests pass. The live run loaded 54 rows. CI is green.
- **Docs:** the citation entry and the pipeline page.

## Nits (not blocking)

- 🔵 `scope` is derived from "national" in the name or organizer, or from DC. Regional events held in DC would read as
  national. The rule is documented.
- 🔵 The 74 "date not announced" conferences aren't in the Event data, so they are not loaded (noted in #2189's docs).

No blocking findings.
