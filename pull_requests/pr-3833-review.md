---
pr: 3833
branch: docs/2341-nightly-cdc-inventory
title: "docs(dbt): list the nightly selector's models and each source's change column"
author: cloud worker 1 (Claude Code)
reviewed_at: 2026-12-15
reviewer: coordinator
verdict: approve-with-nits
---

# PR Review: docs(dbt): list the nightly selector's models and each source's change column

## Summary
Adds `hosting.nightly_inventory`, a file-only CLI that reads dbt's `manifest.json` (and optionally `run_results.json`)
and prints the models the nightly selector reaches and the change column of each source they read, plus a generated
snapshot page. It is the first slice of #2341's Measure step; times and row counts need a real build and are left to
`--run-results`. No dbt model, API or served column changes. Approve with nits.

## Scope of Change
- Files changed: 4 (+655 / -1)
- Areas touched: packages (hosting), web_docs
- Commits: 0004e7f docs(dbt): list the nightly selector's models and each source's change column (#2341)
- Range reviewed: `origin/main..0004e7f`

## CI Status
| Check | Status |
|---|---|
| Required checks | read on the head commit before merge |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean (no credentials; the dummy dbt profile used for `dbt parse` lives outside the repo).
- Fabricated data: clean. The snapshot is generated from the manifest; no times or row counts are shown because none
  were measured, and the page says so.
- Personal data: clean.
- Destructive data changes: clean (reads files only).

## Strengths
- Generated, repeatable inventory instead of a hand-typed table that would go stale.
- Honest "none declared" state rather than guessing a loader's columns.
- Rejects `model+` selectors it can't expand instead of silently under-reporting.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- `packages/hosting/src/hosting/nightly_inventory.py`: `NIGHTLY_SELECT` repeats the selector in
  `.claude/commands/nightly-crawl.md`; if the nightly's selector changes, both need updating. Verified by reading both;
  `--select` covers a drift in the meantime.
- The "Sources read" column lists direct reads only, so models fed through staging show `—`; the page states this.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Pass | Branch `docs/2341-...`; `Refs #2341` (first slice of a larger issue) |
| Conventional Commits | Pass | co-author trailer present |
| No fabricated data | Pass | |
| New Python in `packages/` | Pass | `python -m hosting.nightly_inventory` |
| dbt for transformations | Pass | no SQL logic in Python |
| Naming / Keys / Calendar years | n/a | |
| Docs | Pass | kebab-case page with frontmatter under `web_docs/docs/development/` |
| Telemetry and logging | Pass | loguru |
| Tests | Pass | 5 new tests |
| Shared libraries | Pass | new module only; no existing `hosting` code changed |

## Test Coverage
`pytest packages/hosting/tests/test_nightly_inventory_2341.py`: 5 passed locally (isolated venv). `ruff check` and
`ruff format --check` clean. `dbt parse` ran with a dummy profile; the warehouse isn't reachable from the cloud
session, so `dbt ls` against it wasn't run (no model changed).

## Verdict
approve-with-nits: merge once the required checks are green.
