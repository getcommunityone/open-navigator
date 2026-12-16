---
pr: 3970
branch: fix/945-data-center-actions
title: "fix(dbt): count data center actions consistently in decisions and meeting votes"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: Codex independent reviewer and coordinator
verdict: approve
---

# PR Review for data center decisions and meeting votes

## Summary
Incidental mentions used to inflate the number of data center decisions. Both decision sources and the meeting vote rollup now apply the same headline and outcome rule. The reported false positives are covered alongside real actions. I approve the change based on the independent review and the isolated SQL checks.

## Scope of Change
- Six files in dbt_project and web_docs, 111 additions and 22 deletions
- 6e5bc49 updates matching, tests and documentation
- 0bd2aae and 6d87d29 integrate main
- Reviewed range `4f0e815..6d87d29`

## Follow-up review

Backend Tests flagged two stale generated contracts. Regenerating them changed only the description of a qualifying decision in the decision contract and public API product. No keys, columns or types changed. All 179 contracts and their data products passed `python -m models.odcs --check`. The four scans and whitespace check remain clean. Fresh CI is required.

## CI Status at initial review
| Check | Status at review |
|---|---|
| Frontend Build | Pending |
| Documentation Build | Pending |
| Backend Tests | Pending |
| API Types | Pending |

## Scans
Secrets, fabricated data in served paths, personal data and destructive changes all passed. Example rows are confined to tests.

## Strengths
The shared predicate avoids disagreement between the decision list and meeting vote totals. Positive controls retain land purchases and development contracts.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
None.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue and branch | Yes | Linked to #945 |
| Data contract | Yes | Grain and keys unchanged |
| Documentation | Yes | Describes headline and outcome rules |
| Privacy and provenance | Yes | No new source or personal information |
| Tests | Yes | Both decision sources and vote totals covered |

## Test Coverage
Six SQL fixtures matched on isolated PostgreSQL 16. The dbt run passed 22 checks. The docs build and whitespace checks passed. No production warehouse was accessed. The impact on historical totals remains unmeasured.

## Verdict
Approve subject to the required checks passing on the latest commit.
