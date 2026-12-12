---
pr: 3335
branch: fix/3332-docs-home-links
title: "fix(docs): the docs home page buttons link to the docs under either base URL (#3332)"
author: jcbowyer
reviewed_at: 2026-12-12
reviewer: github-actions
head_sha: 40e9be63c2e05d0ce69e40f714824aa368edd4f8
verdict: approve
---

# PR Review: fix(docs): the docs home page buttons link to the docs under either base URL (#3332)

## Summary

Automated review (#648) for PR #3335 on `fix/3332-docs-home-links`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_docs/src/pages/index.tsx`

## CI Status

See the PR checks on `40e9be63c2e0`.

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

- One file, `web_docs/src/pages/index.tsx`: 7 links now built by `useDocLink()` from `useAllDocsData().default.path`
  (the docs plugin's public client API); the hook runs inside the two components that use it.
- Built twice locally. Local base URL: 0 broken-link entries (5 before), home page hrefs `/docs/for-advocates`,
  `/docs/intro`, etc. Deployed base URL (`/docs/`): the 7 changed links go to `/docs/for-advocates`, `/docs/quickstart`, …,
  and those pages exist in the build. The 3,493 entries under the deployed base URL are identical with and without
  this change (navbar/footer `to: 'docs/...'`), tracked in #3334.
- No routes changed; no data, secrets or personal data involved.

Verdict: **approve**.
