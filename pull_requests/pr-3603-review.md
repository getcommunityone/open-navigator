---
pr: 3603
branch: docs/3602-godaddy-dns
title: "docs(azure): GoDaddy DNS steps for Azure email, with SPF, DMARC and DKIM"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: github-actions
head_sha: 66300753d2f9102d80fca3bb8d2e4b93784c2833
verdict: approve
---

# PR Review: docs(azure): GoDaddy DNS steps for Azure email, with SPF, DMARC and DKIM

## Summary

Automated review (#648) for PR #3603 on `docs/3602-godaddy-dns`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `infra/azure/services/main.tf`
- `web_docs/docs/deployment/cloudflare.md`
- `web_docs/docs/development/azure-services.md`

## CI Status

See the PR checks on `66300753d2f9`.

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
