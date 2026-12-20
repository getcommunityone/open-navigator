---
pr: 4964
branch: feat/4944-self-hosted-ntfy
title: "feat(ops): self-host ntfy on this machine for owner alerts, reached over Tailscale"
author: jcbowyer
reviewed_at: 2026-12-20
reviewer: github-actions
head_sha: e12ba51b4b5ba1ba70a8b937b3dbf184547b2873
verdict: approve
---

# PR Review: feat(ops): self-host ntfy on this machine for owner alerts, reached over Tailscale

## Summary

Automated review (#648) for PR #4964 on `feat/4944-self-hosted-ntfy`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/core-lib/systemd/ntfy-server.service`
- `packages/core-lib/systemd/ntfy-server.yml`
- `packages/core-lib/tests/test_ntfy_server_4944.py`
- `web_docs/docs/development/job-alerts.md`

## CI Status

See the PR checks on `e12ba51b4b5b`.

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
