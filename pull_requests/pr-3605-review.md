---
pr: 3605
branch: chore/3604-one-terraform-root
title: "chore(infra): one Terraform root for Azure services and the Databricks workspace, one deploy command"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: github-actions
head_sha: 45a477d8f528837ad198bc2153ee9a34b776c94e
verdict: approve
---

# PR Review: chore(infra): one Terraform root for Azure services and the Databricks workspace, one deploy command

## Summary

Automated review (#648) for PR #3605 on `chore/3604-one-terraform-root`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `Makefile`
- `infra/azure/README.md`
- `infra/azure/databricks.tf`
- `infra/azure/imports.tf`
- `infra/azure/outputs.tf`
- `infra/azure/providers.tf`
- `infra/azure/services.tf`
- `infra/azure/services/README.md`
- `infra/azure/services/providers.tf`
- `infra/azure/subscriptions.auto.tfvars`
- `infra/azure/variables.tf`
- `infra/azure/versions.tf`
- `web_docs/docs/development/azure-services.md`

## CI Status

See the PR checks on `45a477d8f528`.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets / credentials: clean (heuristic)
- Fabricated data / personal / destructive: see findings

## Strengths

- Automated scans found no secret/credential patterns in added lines.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None from automated heuristics.

### 🔵 Nit (Minor)

None from automated heuristics.

## Verdict

**approve**
