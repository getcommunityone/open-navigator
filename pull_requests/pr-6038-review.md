---
pr: 6038
branch: docs/6037-local-password-out-of-docs
title: "docs: move the local database password out of the public docs (#6037)"
author: jcbowyer
reviewed_at: 2027-01-01
reviewer: github-actions
head_sha: eba0483d59b190699c45c9bd2125497b41146bc4
verdict: request-changes
---

# PR Review: docs: move the local database password out of the public docs (#6037)

## Summary

Automated review (#648) for PR #6038 on `docs/6037-local-password-out-of-docs`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `.env.example`
- `.github/copilot-instructions.md`
- `web_docs/docs/development/agile-navigator-credentials-plan.md`
- `web_docs/docs/guides/county-aggregation.md`
- `web_docs/docs/quickstart.md`

## CI Status

See the PR checks on `eba0483d59b1`.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets / credentials: **findings**
- Fabricated data / personal / destructive: see findings

## Strengths

- (blocked on scan findings below)

## Findings

### 🔴 Blocking (Critical)

- Possible secret or credential pattern matched: `(?i)postgres(ql)?://[^:\s]+:[^@\s]+@…`

### 🟡 Should fix (Important)

None from automated heuristics.

### 🔵 Nit (Minor)

None from automated heuristics.

## Verdict

**request-changes**
