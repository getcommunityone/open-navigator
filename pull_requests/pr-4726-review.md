---
pr: 4726
branch: perf/4724-topic-bill-match-anchor-join
title: "perf(dbt): replace 16KB all_regex in int_topic_bill_match with anchor-token hash join"
author: jcbowyer
reviewed_at: 2026-12-19
reviewer: reviewer (read-only swarm agent)
head_sha: 70d3d9753
verdict: approve
---

# PR Review: perf(dbt): replace 16KB all_regex in int_topic_bill_match with anchor-token hash join

## Summary
Replaces the 15,976-character `all_regex` + full-scan `topic_regex` nested loop in `dbt_project/models/intermediate/int_topic_bill_match.sql` with a `MATERIALIZED` exact-superset anchor-token hash join, `strpos()` C-level prefilter guarded by `case when a.anchor = tok`, `no_anchor_topics` fallback guarded by `exists(...)`, and transaction-scoped `set local enable_mergejoin = off` (avoiding the ~40M-row disk sort that hit `temp_file_limit = 5GB`). Carries `bill_updated_at`/`txt`/`cat_txt` through `new_hits`/`changed_hits` to remove the self-join. Adds `tests/db/test_topic_bill_match_anchor_join_4724.py` and updates `web_docs/docs/development/topic-legislation-map.md` with measured full `dev` timing. Closes #4724; Refs #2137.

## Scans
- **Secrets / Fabricated data / Neutrality / Privacy / Destructive changes / Owner gates:** Clean. Pure query-plan optimization; disposable `_test` DB in tests; no schema, grain, PK, incremental strategy, or hook change.
- **Correctness:** Clean. Exact-superset proof verified in #144; `70d3d9753` preserves `union` deduplication (`bill_uid` functionally determines carried columns), keeps `enable_mergejoin = off` transaction-scoped, and satisfies `#4724` Done-when with measured full-warehouse timing.
- **Conventions & sync:** Clean. Branch `perf/4724-topic-bill-match-anchor-join` (slug 28 chars), `Closes #4724` / `Refs #2137`, Jira Attributes table (`OPS` / `OPS-5.1`), `jcbowyer` (`Trusted author` passed), docs updated in same PR.

## Verification
- Full PR diff and delta commit `70d3d9753` inspected directly.
- Author reported: live full `dev` build `PASS=37 WARN=0 ERROR=0` (`int_topic_bill_match`: `173,215` rows in `635.41s`; `gold.topic_legislation_bill`: `172,918` rows in `276.60s`), 2,000-bill equivalence check (`213/213`, `only_old=0`, `only_new=0`), `pytest` (`4 passed`), `ruff check` (`All checks passed!`), and `dbt parse` exit 0.
- Wait for CI checks to turn green and update branch if `BEHIND` blocks merge.

## Findings

### Blocking
None.

### Should fix
None.

### Nits
- `tests/db/test_topic_bill_match_anchor_join_4724.py`: duplicates the CTE SQL inline rather than compiling the model SQL directly (optional future hardening).
