---
pr: 4475
branch: cursor/fix-1825-nightly-safe-wire-c8ad
title: "fix(hosting): wire nightly_safe and guard into /nightly-crawl (#1825)"
author: cursoragent
reviewed_at: 2026-12-18
reviewer: the authoring agent (no separate reviewer; replaces github-actions heuristic #648)
head_sha: a1b148126
verdict: approve-with-nits
---

# PR Review: fix(hosting): wire nightly_safe and guard into /nightly-crawl (#1825)

## Summary

Wires the existing `nightly_safe` selector and `hosting.nightly_guard` into
`/nightly-crawl` steps 4–5, and gates Neon publish on the owner's word in the
session. Adds `--models-file` so the guard can check the exact `dbt ls` list
without walking protected upstream. Uses `Refs #1825` because the Drive backup
Done-when item stays with the owner. Nothing blocking. Author wrote this review.

## Scope of Change

- Files changed: 6 (+ review)
- Areas touched: hosting / agent command / web_docs / ci (cherry-pick)
- Commits:
  - `ec7f1f5ed` fix(hosting): wire nightly_safe and guard into /nightly-crawl (#1825)
  - `a1b148126` chore(ci): accept Cursor cloud agent branch names in PR conventions
- Range reviewed: `origin/main..a1b148126`

## CI Status

Subscribed. Required checks must be green before merge. **Do not merge without
human APPROVE.**

## Scans (secrets, fabricated data, personal data, destructive data changes)

- **Secrets:** none.
- **Fabricated data:** none.
- **Personal data / privacy:** none.
- **Nonprofit and neutral:** n/a.
- **Destructive or bulky data changes:** none (command/docs/guard only).

## Findings

### 🔴 Blocking

None.

### 🟡 Should fix

None.

### 🔵 Nits

1. **`.venv_dbt` vs `.venv-dbt`.** The command file already mixes names; this PR
   follows the file's existing `.venv_dbt` when cwd is `dbt_project`. A follow-up
   could standardize on repo-root `.venv-dbt` per the Cursor dbt rule.
2. **Issue stays open** for the Drive backup Done-when; do not retitle to `Closes`.
3. **Cherry-pick `822c2f343`** overlaps #4453 until that lands.

## Local verification

- `pytest packages/hosting/tests/test_nightly_guard_1825.py -q` → 12 passed

## Issue Done when (partial)

| Check | Met? |
|---|---|
| Step 4 builds no protected model | Yes (`nightly_safe` + check-selection) |
| Row counts before/after; stop on shrink | Yes (counts + compare) |
| Fresh backup to Drive | No — owner / laptop |
| Step 5 on owner's word | Yes |
| Docs say so | Yes |

## Verdict

`approve-with-nits` — merge only after required CI is green **and** a human APPROVE.
Leave #1825 open for the backup item.
