---
pr: 4967
branch: docs/4966-always-run-jira-sync
title: "docs(agents): always run Jira tracker_sync immediately after opening an issue (#4966)"
author: jcbowyer
reviewed_at: 2026-12-20
reviewer: coordinator (Antigravity)
verdict: approve
---

# PR Review: docs(agents): always run Jira tracker_sync immediately after opening an issue (#4966)

## Summary

Strengthens `AGENTS.md` to explicitly require running `~/projects/agile-navigator/.venv/bin/python ~/projects/agile-navigator/scripts/tracker_sync.py attach --apply` (falling back to `python3`) immediately after opening any GitHub issue, before starting work or opening the PR.

## Hold for owner merge

Per `AGENTS.md`, PRs that change agent rules wait for the owner to say "merge".

## Scope of Change

- `AGENTS.md`

## Scans

- **Secrets:** none.
- **Fabricated data:** none.
- **Personal data:** none.
- **Destructive data changes:** none.

## Findings

### 🔴 Blocking

None.

### 🟡 Nits

None.
