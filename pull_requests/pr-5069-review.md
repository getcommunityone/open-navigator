---
pr: 5069
branch: fix/5062-discover-offload-packages
title: "fix(infra): move Discover offload helper into packages and drop the broken container (#5062)"
author: jcbowyer
reviewed_at: 2026-12-21
reviewer: coordinator
verdict: approve
---

# PR Review: fix(infra): move Discover offload helper into packages and drop the broken container (#5062)

## Summary

Ports the remaining Discover offload helper into `packages/scrapers`, removes the frozen `scripts/` runner and the
broken Dockerfile, and keeps Azure upload/job start opt-in. No Terraform apply.

## Scans

| Scan | Result |
|---|---|
| Secrets | Pass — default Azure names match the prior script; no credentials |
| Fabricated data | Pass |
| Personal data | Pass |
| Nonprofit / neutral | Pass |
| Destructive / bulky data | Pass — file deletes are the unused helper and broken Dockerfile; no warehouse DROP; no cloud delete |

## Findings

None blocking.

## Verification

- `pytest` on the new run tests, existing offload tests, and the Azure no-apply test — 12 passed
- `ruff check` on touched Python — pass
- Done-when: script gone, helper in packages, Dockerfile gone until Blob worker exists, default Terraform still gated by #5063

## Verdict

`approve`
