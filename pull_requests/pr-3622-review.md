---
pr: 3622
branch: docs/3620-anthropic-nonprofit
title: "docs(readme): add Anthropic's nonprofit program to the software grants"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: coordinator
verdict: approve
head_sha: 902e2865b06eb057bff56124ec31baf960275918
---

# PR Review: docs(readme): add Anthropic's nonprofit program to the software grants

## Summary

The software-grants list in the root README and in `web_docs/docs/development/sponsors.md` gains Anthropic's nonprofit program, linked to the public Claude for Nonprofits page. VidNavigator stays Gold, with the star and the existing site and GitHub links. The diff adds no dollar amount, credit balance, account email or key. The two pages name the same organization, In-kind tier and URL. Verdict is approve.

## Scope of Change

- Files changed: 2 (+4 / -2, excluding this review file)
- Areas touched: web_docs (README is the repo root; the governed page is `web_docs/docs/development/sponsors.md`)
- Commits: `902e2865b` docs(readme): add Anthropic's nonprofit program to the software grants
- Range reviewed: `9e7deeb0c..902e2865b`

## CI Status

| Check | Status |
|---|---|
| Frontend Build (TypeScript + Vite) | pending on `902e2865b` at review time |
| Documentation Build (Docusaurus) | pending on `902e2865b` at review time |
| Backend Tests (Python) | pending on `902e2865b` at review time |
| API Types (OpenAPI -> TypeScript) | pending on `902e2865b` at review time |
| PR conventions (linked issue) | pending on `902e2865b` at review time |

Markdown only. No package tests, ruff or `tsc` apply. Documentation Build is the check that compiles the sponsors page. `web_docs/node_modules` is not installed in this worktree, so the docs build was left to CI.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: clean. The only new URL is `https://claude.com/solutions/nonprofits`. No keys, tokens, cookies or credentialed URLs.
- Fabricated data: clean. No dollar amount, seat count or credit balance. Prices shown on the public program page are not copied. The gives line is the program the owner named.
- Personal data: clean. No addresses, emails or account names.
- Destructive data changes: clean. No cache, parquet or warehouse edits.
- Privacy and data ethics: clean. A public organization and its public program page. No private person, minor or contact. CareQuest is not mentioned.

## Strengths

- VidNavigator's Gold line, star, site and GitHub links are unchanged.
- The README bullet and the sponsors table use the same program name and the same URL.
- The 2026-12-09 sentence no longer covers Anthropic. The docs page says the owner named this program on 2026-12-14. Esri (#2859) stays unlisted.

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
| Issue first | Pass | Branch `docs/3620-anthropic-nonprofit`. PR body says `Closes #3620`. Issue has Problem, Done when, Contract and Read first, plus the Attributes table. No plan story fits the public list (the grant-register stories track status and renewal dates), so it sits on 2026-Q4/TRIAGE, as #3612 did. Jira subtask SCRUM-2381 is under that triage story. |
| Conventional Commits | Pass | `docs(readme): ...` with a co-author trailer. |
| No fabricated data | Pass | No amounts or counts added. |
| New Python in `packages/` | Pass | No Python. |
| dbt for transformations | Pass | No SQL. |
| Naming | Pass | Not applicable. |
| Keys | Pass | Not applicable. |
| Calendar years | Pass | The confirmation date is prose, not a year column. |
| Scope label matches filter | Pass | Not applicable. |
| Match evidence on filtered tiles | Pass | Not applicable. |
| Docs | Pass | Existing page under `web_docs/docs/development/`, kebab-case, frontmatter kept. No new root markdown. |
| Telemetry and logging | Pass | Not applicable. |
| Tests | Pass | Copy-only change. Documentation Build covers the page. No new served behaviour. |
| Shared libraries | Pass | No package change. |

## Test Coverage

No new behaviour in the API or the app. The URL was read from Anthropic's Claude for Nonprofits page on 2026-12-15. The README list and the sponsors table were compared by hand. VidNavigator's Gold line was left as it stood after #3614.

## Verdict

approve. Nothing blocking. Merge once the required checks are green on the latest commit and GitHub reports the pull request MERGEABLE.
