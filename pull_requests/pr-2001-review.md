---
pr: 2001
branch: ccr-ccd377ee-7jfkuc
title: "docs(agents): trim root CLAUDE.md and move web_app/api rules to nested files"
author: agent session (Claude Code)
reviewed_at: 2026-12-05
reviewer: coordinator
verdict: approve-with-nits
---

# PR Review: docs(agents): trim root CLAUDE.md and move web_app/api rules to nested files

## Summary
Docs-only change to the agent rule files. It removes content from the root `CLAUDE.md` that the codebase already tells an agent, plus two repeated lines. It moves the two Frontend UX rules and the React/FastAPI OpenTelemetry guidance into new `web_app/CLAUDE.md` and `api/CLAUDE.md` files, and leaves pointers in the root. A script checked that the moved text matches the original word for word. Every never/always rule stays in the root file. Verdict: approve-with-nits. The only nit is the branch name, which the session assigned.

## Scope of Change
- Files changed: 3 (+72 / -75)
- Areas touched: agents (CLAUDE.md, web_app/CLAUDE.md, api/CLAUDE.md)
- Commits: 862fa65 docs(agents): trim root CLAUDE.md and move web_app/api rules to nested files
- Range reviewed: `dbfa4ce..862fa65`

## CI Status
| Check | Status |
|---|---|
| Frontend Build, Documentation Build, Backend Tests, API Types | read on head before merge |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean (the diff matches only rule text containing the word "key").
- Fabricated data: clean (no served code path touched).
- Personal data / privacy: clean.
- Destructive data changes: clean.

## Strengths
- The Frontend UX sections, FastAPI OTel and React OTel blocks were checked against the original with a substring script: all three are verbatim.
- Safety-critical rules (no fabricated data, privacy, branch/PR workflow, `scripts/` frozen, `data/cache/`) remain always-loaded.
- The backend half of the match-evidence rule also has a pointer in `api/CLAUDE.md`, so API-only work still sees it.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- The branch `ccr-ccd377ee-7jfkuc` is not `<type>/<issue>-<slug>`. The cloud session assigned it and does not allow pushing elsewhere. The `PR conventions` check may flag it. It is not a required check.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Partial | #2000 has all four parts; `Closes #2000`; branch name is the session's |
| Conventional Commits | Yes | co-author trailer present |
| Docs | Yes | no new root `.md`; nested CLAUDE.md files are agent rule files |
| Agent-rule change waits for owner | Yes | owner said "merge" in the session |
| Others (data, Python, UI, telemetry) | n/a | no code changed |

## Test Coverage
No code changes, so there are no tests. Moved text verified verbatim against the pre-change file.

## Verdict
approve-with-nits. Merge once the required checks are green.
