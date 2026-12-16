---
pr: 3931
branch: fix/1825-nightly-guard
title: "fix(hosting): nightly guard for protected models and gold shrinkage (#1825)"
author: claude (cloud worker 6)
reviewed_at: 2026-12-16
reviewer: coordinator
verdict: approve-with-nits
---

# PR Review: fix(hosting): nightly guard for protected models and gold shrinkage (#1825)

## Summary
This adds `hosting.nightly_guard`, a read-only CLI with three subcommands. `check-selection` fails when the nightly selection reaches a protected model. `counts` and `compare` together fail when a gold table shrank past a share. The module reuses `nightly_inventory`'s manifest walk, so both tools agree on what a `+model` selects. It fails safe in the places that matter: an empty protected list exits 2, it won't count without a local warehouse URL, and a vanished table counts as a 100% shrink. Nothing calls it yet. Wiring it into the nightly command and tagging the models are owner-gated follow-ups, and the PR lists them. Verdict: approve-with-nits.

## Scope of Change
- Files changed: 3 (module, tests, docs page)
- Areas touched: packages (hosting), web_docs
- Commits: 5eddc8f31189 fix(hosting): nightly guard for protected models and gold shrinkage (#1825)
- Range reviewed: `f9804fab5446..5eddc8f31189`

## CI Status
| Check | Status |
|---|---|
| Frontend Build | pending at review time (see the PR checks) |
| Documentation Build | pending at review time |
| Backend Tests | pending at review time |
| API Types | pending at review time |
| PR conventions | pending at review time |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean. A database URL is read from the environment, never logged.
- Fabricated data in a served path: clean (no served path).
- Personal data / privacy: clean.
- Destructive or bulky data changes: clean. Only `SELECT` statements run, in a read-only autocommit session. A test asserts every statement is a SELECT.

## Strengths
- "No list" is told apart from "nothing protected": the check refuses to pass on an untagged manifest.
- Identifiers in the count query are double-quoted with `"` escaped, and the table names come from dbt's manifest, not user text.
- It won't count without a local URL: `database_url()` ignores Neon variables, and a test pins that.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
None.

### 🔵 Nits / suggestions (Minor)
- `counted_tables` uses the node's `schema` field. A model with a custom `alias` in another database isn't handled, but this project uses one database.
- Exact `count(*)` on the largest gold tables can take minutes. If that turns out too slow on the nightly, a later slice can count only the tables the run actually rebuilt (from `run_results.json`).

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first, branch `<type>/<issue>-<slug>` | Yes | #1825, `fix/1825-nightly-guard`. `Refs`, because this is one slice |
| Conventional Commits | Yes | Co-author trailer present |
| New Python in `packages/` | Yes | `python -m hosting.nightly_guard` with argparse `main()` |
| dbt for transformations | Yes | No SQL logic beyond counting |
| Docs | Yes | `web_docs/docs/development/nightly-rebuild-guard.md` |
| Telemetry and logging | Yes | `loguru`, `logger.success` on a pass |
| Tests | Yes | 10 new tests |
| Shared libraries | Yes | New module only. I ran `nightly_inventory`'s tests beside it |
| Agent rules | n/a | `.claude/commands/nightly-crawl.md` is left for the owner |

## Test Coverage
`packages/hosting/tests/test_nightly_guard_1825.py`: 10 tests covering every exit code, both protected-list sources, the shrink edge cases, read-only counting against a fake connection, and refusing a Neon-only environment. Run locally with `test_nightly_inventory_2341.py`: all pass. `ruff check` is clean.

## Verdict
approve-with-nits: ready to merge once the required checks are green.
