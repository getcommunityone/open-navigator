---
pr: 4113
branch: chore/237-retire-ordinance-marts
title: "chore(dbt): retire the never-filled ordinance marts in favour of local_legislation"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: subagent (general-purpose, read-only) and coordinator (cloud worker 1)
verdict: approve
---

# PR Review: chore(dbt): retire the never-filled ordinance marts in favour of local_legislation

**Held for the owner (`hold: dbt rebuild`):** deletes dbt models, a seed and two sources, and changes the publish macro.

## Summary
Removes `ordinances`, `ordinance_amendments`, their staging models, the never-created bronze sources and the
`ordinance_status_map` seed, as the owner decided on #237, and publishes `local_legislation_action` (state-filtered
through `local_legislation`) so the detail page in #4114 can show actions. The reviewer found no remaining reference
anywhere (dbt, selectors, contracts, seeds, packages, scripts, Makefile, CI) and valid YAML. Verdict: approve, for the
owner to merge after a rebuild.

## Scope of Change
- Range reviewed: `a72072259..HEAD`. Areas: dbt_project, packages (hosting test), web_docs.

## CI Status
| Check | Status |
|---|---|
| Required checks | running at review time; local publish, sync, protected-tag and dbt-adjacent pytest 455 passed. `dbt parse` could not run here (dbt Hub blocked for `dbt deps`) |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets, fabricated data, personal data: clean.
- **Destructive:** model, seed and source removals (all empty, never published). Nothing is dropped in a warehouse; the owner drops the empty `gold.ordinances`, `gold.ordinance_amendments`, staging views and seed table by hand. This is why the PR is held.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- Merge #4114 first, so the API never reads the retired marts after they are gone (harmless either way).
- Dropping the built empty relations is an owner step, listed in `ordinance-schema.md`, "Retired".

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Pass | `chore/237-...`, `Refs #237` |
| Conventional Commits | Pass | |
| dbt / DAG check | Pass | no `ref`/`source` to any removed name; `dbt ls` not runnable here |
| Keys | n/a | removals; `local_legislation_action` already declares its PK and FKs |
| Destructive changes wait for the owner | Pass | labelled `hold: dbt rebuild` |
| Docs | Pass | `ordinance-schema.md` "Retired", dated note in the 2026-11-30 plan |
| Tests | Pass | protected-tag test leaves the four retired models out by name |

## Verdict
approve (owner merges after a dbt rebuild)
