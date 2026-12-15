---
pr: 3785
branch: docs/3721-worktree-cleanup
title: "docs(agents): remove safe linked worktrees after merge"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: Codex Cloud (coordinator self-review)
verdict: approve
---

# PR Review: docs(agents): remove safe linked worktrees after merge

## Summary
The new rule assigns cleanup to the agent after merge. It protects work that Git cannot see and requires confirmation before handling another session's checkout. The instructions cover #3721 and perform no cleanup themselves.

## Scope of Change
- Files changed: 1 (+7 / -0)
- Areas touched: agents
- Commits: 4f2662a docs(agents): remove safe linked worktrees after merge
- Range reviewed: `f3f3c5e..4f2662a`

## CI Status
| Check | Status |
|---|---|
| Frontend Build | queued |
| Documentation Build | queued |
| Backend Tests | queued |
| API Types | queued |
| PR conventions | not listed at review time |

## Scans (secrets, fabricated data, personal data, destructive data changes)
Secrets clean. Fabricated data clean. Personal data clean. Destructive data changes clean. The diff contains only guidance.

## Strengths
The head comparison catches later commits. The ignored file check protects local files that a normal status can miss.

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
| Issue first | Yes | Four sections in #3721, matching branch and closing reference |
| Conventional Commits | Yes | docs scope and co-author trailer |
| Docs | Yes | Existing AGENTS.md in the requested section |
| No fabricated data | Yes | No served content |
| Python, dbt, naming, keys, calendar years, filters, evidence, telemetry, shared libraries | N/A | No application changes |
| Tests | Yes | Manual command and acceptance checks for prose |

## Test Coverage
`git diff --check` passed. Verified the worktree listing, ignored file listing and removal syntax with Git help. No worktree was removed. The site excludes this root file. Local npm installation reported integrity warnings, so the site build remains for CI.

## Verdict
Approve. Wait for owner authorization for agent rules and green required checks on the latest head before merging.
