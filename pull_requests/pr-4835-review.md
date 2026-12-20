---
pr: 4835
branch: fix/4821-stg-youtube-event-missing
title: "fix(youtube): give rebuild command when stg_youtube__event is missing (#4821)"
author: jcbowyer
reviewed_at: 2026-12-20
reviewer: reviewer (read-only swarm agent)
verdict: approve
---

# PR Review: fix(youtube): give rebuild command when stg_youtube__event is missing (#4821)

## Summary
Updates `load_youtube_rows()` in `packages/ingestion/src/ingestion/youtube/promote_to_c1_event.py` (+14/-4) to turn a missing `staging.stg_youtube__event` `UndefinedTable` error into an actionable `RuntimeError` naming `dbt run --select stg_youtube__event` (re-raising unrelated `UndefinedTable` errors), adds 2 unit tests in `packages/ingestion/tests/test_promote_jurisdiction_name_from_staging.py` (+21/-3), and updates `web_docs/docs/development/batch-load-tab.md` (+4/-2). Appropriately uses `Refs #4821` because `log_statement = none` prevents proving the exact past `DROP` statement.

## Scans
- **Secrets / Fabricated data / Neutrality / Privacy / Destructive changes / Owner gates:** Clean. Actionable error handling, tests, and docs only.
- **Conventions & sync:** Clean. Branch `fix/4821-stg-youtube-event-missing` (slug 25 chars), `Refs #4821`, Jira Attributes table (`2026-Q4/TRIAGE` / `SCRUM-2857`), `jcbowyer`, docs updated in same PR, no overlap with open PRs `#4761`/`#4763`/`#4832`/`#4833`/`#4834`.

## Verification
- Full diff, issue #4821, and open PR list inspected directly.
- Author reported: `pytest` (`3 passed`), `ruff check --select F,E9,W6` clean, and live read-only `dev` check (`301,662` rows in `staging.stg_youtube__event`; `promote_to_c1_event --states AL --dry-run` found `1,890` eligible events).
- Wait for CI checks to pass green before merging.

## Findings

### Blocking
None.

### Should fix
None.

### Nits
- Optional: mention `dbt_project/` directory in the `RuntimeError` message alongside `dbt run --select stg_youtube__event`.
