---
pr: 3336
branch: fix/3334-docs-prefix
title: "fix(docs): footer links stop doubling /docs under the deployed base URL (#3334)"
author: jcbowyer
reviewed_at: 2026-12-12
reviewer: github-actions
head_sha: 493a22ab707f671a74537f8629260aeedd7a196f
verdict: approve
---

# PR Review: fix(docs): footer links stop doubling /docs under the deployed base URL (#3334)

## Summary

Automated review (#648) for PR #3336 on `fix/3334-docs-prefix`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_docs/docusaurus.config.ts`

## CI Status

See the PR checks on `493a22ab707f`.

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

## Coordinator review

Checked by the overnight coordinator (2026-12-12).

- One file, `web_docs/docusaurus.config.ts`: 7 footer `to:` values now come from `docsRoute()`, whose condition is the
  same as the docs plugin's `routeBasePath` (and the search plugin's `docsRouteBasePath`) in the same file.
- Built both ways. Deployed base URL: 3,493 broken-link entries before, 0 after. Local base URL: the remaining 5 are
  the docs home page buttons, fixed in #3335. Footer hrefs are `/docs/<page>` in both builds.
- No routes changed; no data, secrets or personal data involved.

Verdict: **approve**.
