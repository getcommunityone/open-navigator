---
pr: 4014
branch: fix/1825-protected-tag-nightly-safe
title: "fix(dbt): tag the 315 protected models and add the nightly_safe selector"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: coordinator (cloud worker 2, the session that wrote the change)
verdict: approve-with-nits
---

# PR Review: fix(dbt): tag the 315 protected models and add the nightly_safe selector

## Summary

Adds the `protected_after_drop` tag to the 315 models on the bronze rebuild plan's list and a `nightly_safe` selector
that leaves them out, with a test that keeps the tags equal to the plan. Held with `hold: dbt rebuild`.

## Scope of Change

- Files changed: 4, plus this review
- Areas touched: dbt config (`dbt_project.yml`, `selectors.yml`), packages (hosting tests), web_docs
- Range reviewed: `origin/main..fix/1825-protected-tag-nightly-safe`

## Scans (secrets, fabricated data, personal data, destructive data changes)

- **Secrets / fabricated data / personal data:** none.
- **Destructive changes:** none. Tags and a selector change no table; they narrow what a rebuild may touch.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None.

### 🔵 Nit (Minor)

- `dbt_project.yml` grows by 335 lines; the list could later move to a generated file if dbt allows it.
- `nightly_safe` builds none of the seven end models (all protected). The PR says so plainly; the owner may want a
  different nightly selection until bronze is recovered.

## Compliance

| Rule | Result |
|---|---|
| Issue first | Branch `fix/1825-…`, `Refs #1825` |
| dbt DAG | `dbt ls --selector nightly_safe`: 33 models, 0 protected; old selection 86 |
| Agent rules | `.claude/commands/nightly-crawl.md` untouched (owner's) |
| Docs | nightly-rebuild-guard.md |
| Tests | 2 new; `packages/hosting` tests 155 passed |

## Verdict

approve-with-nits. Do not merge without the owner: `hold: dbt rebuild`.
