---
pr: 2541
issue: 2540
verdict: approve-with-nits
reviewer: coordinator (Claude Code)
date: 2026-12-08
---

# PR #2541 review: script roles for homelessness, a loved one in prison, and talking politics with family

## Scans
- **Secrets:** none.
- **Fabricated data in a served path:** none. The only figures are course lengths. "About 40 minutes" comes from Braver Angels listings; "about an hour" is from the owner's description.
- **Personal data:** none. The roles ask nothing about the person being helped, and their notes say so.
- **Destructive data changes:** none. There is no SQL or warehouse change.

## Findings
- 🟡 **Nit: Homeless Training's free course.** The free introductory course is described as the owner gave it. A web search on 8 Dec 2026 found dated free sessions and library-provided access, but no current free listing on homelesstraining.com. The role links the site and doesn't promise a date. Re-check if the offer changes.
- 🟡 **Nit: pre-existing ruff issues.** `ruff check` on `packages/mcp-server/tests` reports import-order (I001) warnings on files this PR doesn't touch. They are left as they were.

## Checks
- `pytest packages/mcp-server/tests` with worktree source: 70 passed.
- The docs-page-equals-code test passes.
- `ruff check` on `src` is clean.
- Required CI: see the PR's Checks tab.

## Rules
- Issue first: #2540 has all four parts.
- The branch name follows the convention.
- Docs are in the same PR: `citations.md`, `mcp-server.md`, `script-templates.md`.
- Outside guidance is linked and paraphrased, not copied, and no partnership is implied (AGENTS.md, third-party sources).
