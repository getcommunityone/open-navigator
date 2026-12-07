---
pr: 2399
branch: docs/2390-lakebase-production
title: "docs(deployment): production database moved from Neon to Databricks Lakebase"
author: jcbowyer
reviewed_at: 2026-12-07
reviewer: coordinator
verdict: approve
---

# PR Review: docs(deployment): production database moved from Neon to Databricks Lakebase

## Summary
Docs only. Records the owner-directed move of production from Neon to Databricks Lakebase on 2026-12-07 (#2390):
where it runs, how it was moved and checked, how to connect (including the VPN note), the refresh status and rollback.
The facts match the run: 128 tables and 1,686,914 rows matched; the Space restarted in 64 s; live routes return 200.
Approve.

## Scope of Change
- Files changed: 1 (+~90), `web_docs/docs/deployment/lakebase-production.md`
- Areas touched: web_docs
- Commits: docs(deployment): production database moved from Neon to Databricks Lakebase (#2390)
- Range reviewed: `origin/main..docs/2390-lakebase-production`

## CI Status
| Check | Status |
|---|---|
| Frontend Build | pass |
| Documentation Build | pass |
| Backend Tests | pass |
| API Types | pass |
| PR conventions | pass |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** clean. The page names the role and the endpoint host, never the password. The connection string stays in
  the local `.env` and the Space secret.
- **Fabricated data:** clean. Every figure comes from the run's own output.
- **Personal data:** none.
- **Destructive data changes:** none (docs only).

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- Update the Refresh section when a Lakebase publish target is built.
