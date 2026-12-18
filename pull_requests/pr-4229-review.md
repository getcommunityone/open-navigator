---
pr: 4229
branch: feat/4213-our-town-weekly
title: "feat(web): call the weekly town newsletter Our Town Weekly everywhere"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: coordinator
head_sha: 27a40181e3faa4f915b63d840d00c0bb02740a9f
verdict: approve-with-nits
---

# PR Review: call the weekly town newsletter Our Town Weekly everywhere

## Summary

Words only: the site, the weekly email and the unsubscribe page now use one name, with the place at the end. Addresses,
API fields and tables are unchanged. Nothing blocking.

## Scope of Change

- Files changed: 32 (+151 / -94)
- Areas touched: web_app, packages/core-lib, api (one answer's wording), web_docs

## CI Status

The required checks must be green on the final commit before merge.

## Scans (secrets, fabricated data, personal data, destructive data changes)

All clean. The one database address in the diff is a reformatted test line with an example host.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

None.

### 🔵 Nits / suggestions (Minor)

- The name is held twice, in `newsletter.ts` and `newsletter.py`. Each file points to the other; nothing checks they match.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | yes | Closes #4213; the nickname line is #4212 |
| Conventional Commits | yes | |
| No fabricated data | yes | No nickname is shown until a checked one exists |
| Scope label matches filter | yes | The page and tab titles still name the place and week |
| Docs | yes | Weekly edition, email, follows, navigation and site map pages |
| Shared libraries | yes | core-lib tests and the API's unsubscribe tests ran |

## Test Coverage

250 Python tests and 91 page tests passed locally, with the new title, subject, heading and stop-link wording asserted.

## Verdict

approve-with-nits. Merge when the required checks are green.
