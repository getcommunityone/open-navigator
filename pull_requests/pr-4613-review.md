---
pr: 4613
branch: fix/4598-trusted-author-rest-association
title: "fix(ci): Trusted author asks the REST API when the event payload says CONTRIBUTOR"
author: jcbowyer
reviewed_at: 2026-12-18
reviewer: coordinator
verdict: approve
head_sha: 638744eca
---

# PR Review: Trusted author asks the REST API when the event payload says CONTRIBUTOR

## Summary
#4595 already lets a `TRUSTED_APPROVERS` login pass when the event payload says `CONTRIBUTOR`. This change covers the remaining case in #4598: when that payload says `CONTRIBUTOR`, `NONE`, or is empty, the check reads the pull request's REST `author_association` before it fails. An outside author still needs `external-approved`. Tests cover the REST pass, the REST fail, and `main()`. Verdict is approve.

## Scope of Change
- Files changed: 3 (+85 / -1)
- Areas touched: ci, web_docs
- Commits: 638744eca fix(ci): look up the REST author association when the event payload hides membership
- Range reviewed: `origin/main..HEAD`

## CI Status
| Check | Status |
|---|---|
| Frontend Build (TypeScript + Vite) | not started at review |
| Documentation Build (Docusaurus) | not started at review |
| Backend Tests (Python) | not started at review |
| API Types (OpenAPI -> TypeScript) | not started at review |

Local pytest for `tests/test_author_trust_4510.py` passed (20 tests). Ruff passed on the changed Python. Merge waits until the required checks are green.

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean. The token is read into the request header and is not printed.
- Fabricated data: clean.
- Personal data: clean.
- Destructive data changes: clean.

## Strengths
- The lookup runs only when the event association cannot see private membership.
- A REST failure leaves the event association in place, so an outside author still fails closed.
- The docs page for outside contributions records the lookup.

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
| Issue first | yes | Branch `fix/4598-trusted-author-rest-association`; PR closes #4598; issue has the four parts and the Attributes table |
| Conventional Commits | yes | |
| Docs | yes | `outside-contributions.md` updated with the behavior |
| Tests | yes | REST MEMBER passes; REST CONTRIBUTOR fails; `main()` covered |

## Test Coverage
- `tests/test_author_trust_4510.py`: 20 passed locally, including the new #4598 cases.
- This pull request's own Trusted author run still uses the base-branch script, as `pull_request_target` requires.

## Verdict
approve. Merge when Frontend Build, Documentation Build, Backend Tests, and API Types are green on the latest commit.
