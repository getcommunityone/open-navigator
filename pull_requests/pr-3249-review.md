---
pr: 3249
branch: docs/3248-admin-pages-in-agile-navigator
title: "docs(agents): admin pages and private ops records change in agile-navigator"
author: jcbowyer
reviewed_at: 2026-12-11
reviewer: coordinator (Claude Opus 5.5)
verdict: approve
---

# PR Review: docs(agents): admin pages and private ops records change in agile-navigator

## Summary
This PR adds an AGENTS.md section, "Admin pages live in agile-navigator", and a dated line in
`web_docs/docs/development/agile-navigator.md`. It records the owner's 2026-12-11 ask that future admin work lands in
the private agile-navigator repo (#3125, AN-7). The rule matches the owner's decision in #3125 and the AN-7 epic. It
covers the case that prompted it: #3235 and PR #3245 extended `/admin/data-requests` here, and that work moved to
agile-navigator #18 and PR #19. Docs only, all checks green. Approve.

## Scope of Change
- Files changed: 2 (+16 / -0), plus this review
- Areas touched: agents, web_docs
- Commits: 146b4f023 docs(agents): admin pages and private ops records change in agile-navigator
- Range reviewed: `origin/main..146b4f023`

## CI Status
| Check | Status |
|---|---|
| Frontend Build | pass |
| Documentation Build | pass |
| Backend Tests | pass |
| API Types | pass |
| PR conventions | pass |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data: clean (no served path changed).
- Personal data: clean.
- Destructive data changes: clean.

## Strengths
- The rule says what to do when a page hasn't moved yet: move it first under an AN-7 sub-issue. So an agent isn't
  stuck between "don't change it here" and "it isn't there".
- It names the private records explicitly, drafts and images included. That covers the follow-up email case.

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
| Issue first | Yes | #3248 has all four parts; the branch is `docs/3248-…`; the PR says `Closes #3248` |
| Conventional Commits | Yes | Co-author trailer present |
| Docs | Yes | The dated line goes in an existing page under `web_docs/docs/development/`; no new root `.md` |
| Agent-rule change | Yes | Records the owner's own ask (2026-12-11), so the agent merges it (owner, 12-10/12-11) |

## Test Coverage
Docs only. The Documentation Build passed on CI.

## Verdict
Approve.
