---
pr: 4731
branch: perf/3642-pg-tuning-audit
title: "perf(db): add read-only Postgres tuning checker and 2026-12-19 audit (#3642)"
author: jcbowyer
reviewed_at: 2026-12-19
reviewer: reviewer (read-only swarm agent)
verdict: approve-with-nits
---

# PR Review: perf(db): add read-only Postgres tuning checker and 2026-12-19 audit (#3642)

## Summary
Adds strictly read-only, dry-run-by-default audit script `scripts/maintenance/check_postgres_tuning.py` (+315), offline unit tests `tests/test_check_postgres_tuning_3642.py` (+59), and the 2026-12-19 live audit update to `web_docs/docs/development/dbt-warehouse-performance.md` (+41/-21). Leaves all pending `ALTER SYSTEM` and `pg_ctlcluster 16 navigator restart` commands for the owner. Refs #3642.

## Scans
- **Secrets / Fabricated data / Neutrality / Privacy / Destructive changes / Owner gates:** Clean. Connects `readonly=True`, never prints passwords, never runs `ALTER SYSTEM` or restarts Postgres, and never emits `ALTER SYSTEM RESET ALL` (preserving `temp_file_limit = 5GB`).
- **Correctness & conventions:** Clean. Cluster check warns on non-`16/navigator`; PG 16 unit normalization and `pg_stat_bgwriter` columns are accurate. Branch `perf/3642-pg-tuning-audit` (slug 15 chars), `Refs #3642`, Jira Attributes table (`2026-Q4/TRIAGE (SCRUM-2091)` / `SCRUM-2394`), `jcbowyer` (`Trusted author` passed), docs updated in same PR, no overlap with open PRs `#4730`/`#4732`/`#4733`.

## Verification
- Full diff and open PR list inspected directly.
- Author reported live read-only run against `16/navigator`, `pytest` (`4 passed`), and `ruff check` (`All checks passed!`).
- Both nits addressed in follow-up commit (repo-root `.env` lookup and `-1` sentinel formatting in `_format_current`).

## Findings

### Blocking
None.

### Should fix
None.

### Nits
- Addressed: `scripts/maintenance/check_postgres_tuning.py` now also checks `Path(__file__).resolve().parents[2] / ".env"` when invoked outside the repo root.
- Addressed: `_format_current` returns `"-1"` directly for sentinel values rather than `"-1024B"`.
