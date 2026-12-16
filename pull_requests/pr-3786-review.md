---
pr: 3786
branch: ci/3730-mcp-tests
title: "ci(mcp): run the MCP server suite in Backend Tests"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: Codex Cloud coordinator
verdict: approve
---

# PR Review: ci(mcp): run the MCP server suite in Backend Tests

## Summary
Backend Tests now installs the MCP server and runs its tests explicitly. Placing the installation after the root suite protects existing checks from changes in dependency resolution. I verified that a stale script templates page fails the suite. I approve the change subject to required CI.

## Scope of Change
- Files changed: 1 (+5 / -0)
- Areas touched: ci
- Commits: 90dc145 ci(mcp): run the MCP server suite in Backend Tests
- Range reviewed: `f3f3c5e..90dc145`

## CI Status
| Check | Status |
|---|---|
| Frontend Build | Pending |
| Documentation Build | Pending |
| Backend Tests | Pending |
| API Types | Pending |
| PR conventions | No result visible at review |

## Scans (secrets, fabricated data, personal data, destructive data changes)
Secrets clean. Fabricated data clean. Personal data clean. Destructive data changes clean.

## Strengths
The explicit test directory includes the existing generated page assertion. Installing the package brings in its declared dependencies without copying version pins into the workflow.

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
| Issue first | Yes | Branch and closing reference match #3730. All four issue sections are present. |
| Conventional Commits | Yes | CI scope and co-author trailer verified. |
| No fabricated data | Yes | Workflow only. |
| Tests | Yes | The existing drift assertion now runs in CI. |
| Docs | Yes | No public behavior or contract changes. |
| Python placement, shared libraries, dbt, naming, keys, years, UI, evidence, telemetry | N/A | No application or model changes. |

## Test Coverage
All 115 MCP tests passed on Python 3.12 with the optional PyMuPDF fixture dependency. A temporary edit to the generated page made the expected test fail. I restored the page before the passing run. The workflow parses as YAML and the diff passes whitespace checks. CI covers Python 3.11 and the full repository suite. The optional PDF fixture skips where PyMuPDF is absent.

## Verdict
Approve. Wait for required checks on the final head.
