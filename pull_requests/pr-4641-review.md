---
pr: 4641
issue: 2698
verdict: approve-with-nits
reviewed_at: 2026-12-18
---

# PR #4641 Review (`perf/2698-incremental-topic-bill-match`, closes #2698)

## Summary
- Splits keyword and scope matching out of `topic_legislation_bill` into an incremental intermediate model (`int_topic_bill_match`), a topic match fingerprint view (`int_topic_bill_match_hash`), and a pre/post-hook sync macro (`topic_bill_match_sync`), matching the `#2510`/`#2660` pattern from `int_transcript_keyword_topic`.
- `topic_legislation_bill` reads `int_topic_bill_match` and recomputes `category` and `status` in full (keeping grain, PK, FKs, and ODCS contract unchanged).
- Updates `dbt_project/selectors.yml` (`topic_legislation`) and `web_docs/docs/development/topic-legislation-map.md`.

## Scans
- Secrets / credentials: clean.
- Fabricated data: clean.
- Personal data / privacy: clean (public state legislation only).
- Nonprofit and neutral (`AGENTS.md`, #4310, #4493): clean.
- Destructive or bulky data changes: clean.

## Findings & Resolution

### Blocking
None.

### Should-fix (resolved in follow-up commit)
1. **Timezone-safe `bills.dbt_loaded_at` comparison and doc note:** Switched `int_topic_bill_match.sql` and `topic_bill_match_sync.sql` from session-dependent `b.dbt_loaded_at::timestamp` to `(b.dbt_loaded_at at time zone 'UTC')` (still stored as `timestamp` per contract) and documented in `topic-legislation-map.md` that rebuilding `bills` refreshes `dbt_loaded_at` on all rows (safe full rescan) and abstract-only bronze updates require rebuilding `bills` or running `--vars '{full_run: true}'`.
2. **`query_id` and delimiter safety in `int_topic_bill_match_hash.sql`:** Added `coalesce(t.query_id, '')` and switched the MD5 input from `'|'`-delimited concatenation to `jsonb_build_array(...)::text` so renaming a topic slug forces a rescan and `'|'` in keywords/regexes cannot collide across fields.
3. **Disposable-Postgres test alignment and coverage (`tests/db/test_topic_bill_match_incremental_2698.py`):** Aligned DDL (`matched_term NOT NULL`), hash view (`jsonb_build_array` with `topic_id` and `query_id`), and UTC timestamp comparison; added assertions for deleted bills, Hawaii `^GM ` nominations, zero-match topics in the scan log, `topic_legislation_scope`, `query_id` rename rescan, and removed-topic scan-log pruning.

### Nits (resolved in follow-up commit)
- Added removed-topic pruning to `int_topic_bill_match_scan` inside `topic_bill_match_sync()`.

## Verification
- `ruff check tests/db/test_topic_bill_match_incremental_2698.py` — clean.
- `pytest -q tests/db/test_topic_bill_match_incremental_2698.py` — passed.
- `dbt compile --select int_topic_bill_match_hash int_topic_bill_match topic_legislation_bill` + `dbt ls --select topic_legislation_bill+ --resource-type model` — passed (`topic_legislation_bill` → `topic_outcome_count`).
