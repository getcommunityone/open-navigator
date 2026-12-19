---
pr: 4726
branch: perf/4724-topic-bill-match-anchor-join
title: "perf(dbt): replace 16KB all_regex in int_topic_bill_match with anchor-token hash join"
author: jcbowyer
reviewed_at: 2026-12-19
reviewer: reviewer (read-only swarm agent)
verdict: approve-with-nits
---

# PR Review: perf(dbt): replace 16KB all_regex in int_topic_bill_match with anchor-token hash join

## Summary
Replaces the 15,976-character `all_regex` + full-scan `topic_regex` nested loop in `dbt_project/models/intermediate/int_topic_bill_match.sql` (+105/-38) with a `MATERIALIZED` exact-superset anchor-token hash join, `strpos()` C-level prefilter, single-keyword boundary regex (`kw_rx`), and `no_anchor_topics` fallback for zero-alnum keywords, while materializing `new_bill_text` / `changed_bill_text` once per bill. Adds `tests/db/test_topic_bill_match_anchor_join_4724.py` (+199) and updates `web_docs/docs/development/topic-legislation-map.md` (+9/-2). Closes #4724; Refs #2137.

## Scans
- **Secrets / Fabricated data / Neutrality / Privacy / Destructive changes / Owner gates:** Clean. Pure query-plan optimization; disposable `_test` DB in tests; no schema, grain, PK, incremental strategy, or hook change.
- **Correctness (exact-superset proof):** Clean. Both `keyword` and lowercase `bt.txt` split on `[^a-z0-9]+`, so every `\m(kw)(s|es)?\M` match emits the longest token verbatim (or `+s`/`+es` when last), including punctuated and accented keywords; zero-alnum keywords route through `no_anchor_topics`; `strpos(bt.txt, a.keyword) > 0` cannot drop true matches; `union` deduplicates `(bill_uid, topic_id)`; `topic_regex` still computes `matched_term` identically on matched pairs.
- **Conventions & sync:** Clean. Branch `perf/4724-topic-bill-match-anchor-join` (slug 28 chars), `Closes #4724` / `Refs #2137`, Jira Attributes table (`OPS` / `OPS-5.1`), `jcbowyer`, docs updated in same PR, no overlap with open PR #4725.

## Verification
- Full diff, issue #4724, and open PR list inspected directly.
- Author reported: 2,000-bill live `dev` equivalence check (`213/213`, `only_old=0`, `only_new=0`), `title`-only benchmark (`1.657s/1k` legacy vs `1.253s/10k` new), `pytest` (`4 passed`), `ruff check` (`All checks passed!`), and `dbt parse --no-partial-parse` exit 0.
- Full live `dev` build (`task-808`) is queued behind `strip_timestamps_batch`; CI checks were `QUEUED` at review time.

## Findings

### Blocking
None.

### Should fix
None.

### Nits
- `#4724` Done-when asks for the full live `dev` build (`ERROR=0`) and recorded timing; wait for `task-808` before merging `Closes #4724` (or record the measured runtime on `#4724` / `#2137` once complete).
- `tests/db/test_topic_bill_match_anchor_join_4724.py`: The SQL equivalence test duplicates the CTE SQL inline rather than compiling the model SQL directly, which can drift on future edits.
- `dbt_project/models/intermediate/int_topic_bill_match.sql`: Repeated common tokens in a single bill's text are checked before `union` deduplicates; only worth deduplicating per bill if profiling shows overhead on long abstracts.
