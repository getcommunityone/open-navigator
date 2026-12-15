---
pr: 3713
branch: feat/2319-faith-based-flag
title: "feat(resources): flag faith-based providers in help resources"
author: cloud worker 6 (Claude Code)
reviewed_at: 2026-12-15
reviewer: coordinator (cloud worker 6), against .claude/review-rubric.md
verdict: approve-with-nits
---
# PR Review: feat(resources): flag faith-based providers in help resources

## Summary
Adds a seed-driven faith-based flag to `homeless_resource` (`is_faith_based`, `faith_affiliation`, `faith_basis`)
and carries it through the API, the `find_help` MCP tool and the "Get help here" list as a neutral text label.
The rules are tested against known positives and false positives on a real (throwaway) Postgres. The flag is
true-or-null, so an unmatched name is never called secular. Nothing is ordered or filtered by it. The source-category
and IRS bases are left for #3712 because they need warehouse columns. Approve with nits.

## Scope of Change
- Files changed: 17 (dbt seed, macro, test, mart and schema; API route and test; MCP tool and test; web type, row and test; two docs pages)
- Areas touched: dbt_project / api / packages / web_app / web_docs
- Commits: 93d221b feat(resources): flag faith-based providers in help resources
- Range reviewed: `origin/main..feat/2319-faith-based-flag`

## CI Status
| Check | Status |
|---|---|
| Frontend Build | see PR checks on the head commit |
| Documentation Build | see PR checks |
| Backend Tests | see PR checks |
| API Types | see PR checks |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data in a served path: clean. The label comes from the row's own fields; no constants.
- Personal data / privacy: clean. It flags organizations (public), never a person, and claims nothing about who they serve. The wording is neutral, with no colour or icon.
- Destructive data changes: none; additive columns only.

## Strengths
- Exclusions are cut out of the name before matching, so "St. Mark's Church on Church St" still counts and "Church St" alone doesn't.
- The Louisiana "parish" case is handled by a state-scoped exclusion.
- The API fallback for served copies built before a column now covers every late column, not just `where_inside`.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- `dbt_project/seeds/faith_based_org_rule.csv`: the seed adds a `state_code` column (and `notes`) beyond the issue's contract (`rule_id`, `pattern`, `kind`, `affiliation`). It's needed for the Louisiana parish rule; the PR body records it.
- The map popup (`helpPopupHtml`) doesn't show the label; the list row does. The issue asks for the label next to the name in the list and in the MCP tools, so this is optional.
- The share of the 24,181 rows that get flagged isn't measured yet (no warehouse access from a cloud session). Worth a look after the next dbt build.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | `feat/2319-...`, `Closes #2319`; follow-up #3712 |
| Conventional Commits | ✅ | co-author trailer present |
| No fabricated data | ✅ | |
| New Python in `packages/` | ✅ | nothing in `scripts/` |
| dbt for transformations | ✅ | matching is SQL in dbt (macro + seed) |
| Naming | ✅ | no dim/fact; `state_code` and `state` unchanged |
| Keys | ✅ | seed `rule_id` unique/not_null; mart PK unchanged |
| Calendar years | n/a | |
| Scope label matches filter | n/a | no new filter |
| Match evidence | n/a | |
| Docs | ✅ | homeless-resources.md, help-agent-design.md |
| Telemetry and logging | ✅ | existing span unchanged |
| Tests | ✅ | dbt cases test, API, MCP and vitest tests |
| Shared libraries | ✅ | mcp-server tests run |

## Test Coverage
Ran locally: `dbt build -s faith_based_org_rule assert_faith_based_org_rule_cases` (PASS=22 on Postgres 16),
`dbt compile -s homeless_resource`, `pytest tests/test_api_homeless_resources.py tests/test_api_shelter_points.py`
(15 passed), `pytest packages/mcp-server/tests/test_help.py` (13 passed), `python -m models.odcs --check`,
`npx vitest run GetHelpHere.test.tsx` (13 passed), `npx tsc --noEmit`. Not run: `dbt ls --select homeless_resource+`
and a build on warehouse data (the warehouse isn't reachable from a cloud session).

## Verdict
approve-with-nits: merge when the required checks are green.
