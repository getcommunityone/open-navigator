---
pr: 4512
issue: 4510
branch: ci/4510-trusted-author-check
title: "ci(github): block merging pull requests from outside authors without the owner's approval"
author: jcbowyer
reviewed_at: 2026-12-18
reviewer: claude-code (self-review)
verdict: approve-with-nits
---

# PR Review: block merging pull requests from outside authors

## Summary
Adds a `Trusted author` check, an AGENTS.md rule and a decision page. Outside authors need the owner's `external-approved` label. It changes the agent rules, so the owner merges it (AGENTS.md).

## Security of the check itself
- `pull_request_target` is the risky trigger when a workflow checks out and runs the PR's code. This one checks out only `base.sha` (sparse, the one script, `persist-credentials: false`) and never reads the head. The token is read-only, and no secret other than `GITHUB_TOKEN` is used.
- No PR-controlled field (title, branch, body) reaches a shell. The script reads the event JSON and the label events.
- A test pins all of this: the triggers, the read-only permissions, the base checkout, and no head reference anywhere in the workflow.

## Findings
### 🔴 Blocking
None.
### 🟡 Should fix
None in the diff. Until the owner lists `Trusted author` as a required check in branch protection, an admin merge can still pass a failing check. The PR body and the docs page say so.
### 🔵 Nits
- The label survives new commits pushed after approval. The docs tell the owner to re-check and re-add it. Resetting the approval automatically on `synchronize` could come later.
- `TRUSTED_APPROVERS` is a hard-coded login in the workflow. Adding a second approver means editing the workflow.

## Tests
`tests/test_author_trust_4510.py` (12 tests), together with the existing PR-conventions and auto-review tests: 63 passed. Ruff is clean.

## Verdict
approve-with-nits. Waits for the owner to say "merge", because it changes the agent rules.
