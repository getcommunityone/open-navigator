---
pr: 3998
branch: feat/1090-org-extraction-modules
title: "feat(ingestion): organization extraction modules for bills and ballot measures (dry run)"
author: claude (cloud worker 4, round 5)
reviewed_at: 2026-12-16
reviewer: coordinator
verdict: approve-with-nits
---

# PR Review: feat(ingestion): organization extraction modules for bills and ballot measures (dry run)

## Summary
Adds `ingestion.organizations` (`_common`, `from_bills`, `from_ballot_measures`) per the #1090 contract: name normalization, verbatim span verification, the contract row shape and an idempotent bronze upsert keyed on source key + normalized name. The CLI dry run is the default; `--apply` needs `--yes-paid`, and even then the LLM extractor is not wired (owner-held paid slice). No dbt change, no model call. Verdict: approve-with-nits.

## Scope of Change
- Files changed: 6 (packages/ingestion, web_docs)
- Commit: feat(ingestion): organization extraction modules for bills and ballot measures (dry run)

## CI Status
| Check | Status |
|---|---|
| Frontend Build | see the PR checks |
| Documentation Build | see the PR checks |
| Backend Tests | see the PR checks |
| API Types | see the PR checks |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean. DB URL from the environment.
- Fabricated data: none served; hallucinated spans are dropped.
- Personal data: organization names from public bills and measures only; bronze keeps the source whole (owner, #2313).
- Destructive data changes: none. `CREATE TABLE IF NOT EXISTS` + upsert only.

## Strengths
- `verify_spans` enforces the issue's 'quotes text that appears in its source' rule in code before the dbt test exists.
- The paid gate needs two flags and still refuses until the owner wires the extractor.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
None.

### 🔵 Nits / suggestions (Minor)
- The bill scope SQL is an approximation (no `bill_uid` on `event_bill`, no live-city flag); confirm it in the first warehouse dry run.
- `normalize_org_name` duplicates the rules of `OrganizationMatcher.normalize_org_name`; one shared helper later would keep them from drifting.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first, branch name | Yes | #1090 |
| Conventional Commits | Yes | |
| New Python in packages/ | Yes | `python -m ingestion.organizations.from_bills` |
| dbt for transformations | Yes | extraction only; dbt wiring later |
| GPU and paid compute | Yes | no run; gated |
| Keys | Yes | composite PK declared in the DDL |
| Docs with the change | Yes | `businesses-search.md` |

## Test Coverage
- `test_organizations_from_bills_and_measures.py`: 11 pass. Dry runs against Postgres not run (no warehouse).

## Verdict
approve-with-nits. Merge once the required checks are green.
