---
pr: 4031
issue: 2198
verdict: approve-with-nits
reviewed_at: 2026-12-16
---

# PR #4031 Review (`fix/2198-openpublica-consolidated-overrides`, closes #2198)

## Summary
- Adds reviewed dbt seed `openpublica_government_override` (`dbt_project/seeds/openpublica_government_override.csv` and `_schema_openpublica_government_override.yml`) mapping all 11 previously unmatched Open Publica governments to their canonical `jurisdictions.jurisdiction_id` (`is_government = true`, matching states, zero collisions).
- Wires `openpublica_government_override` as priority-0 (`match_method = 'override'`) in `dbt_project/models/marts/openpublica_jurisdiction_crosswalk.sql` and updates `_schema_meeting_openpublica.yml` and `web_docs/docs/data-sources/openpublica.md`.
- Brings `openpublica_jurisdiction_crosswalk` coverage from 746 / 757 to **757 / 757 (100%)**.

## Scans
- Secrets / credentials: clean.
- Fabricated data: clean (11/11 mappings and 757/757 count verified against live `open_navigator`).
- Privacy / data ethics: clean (public government entities only).
- Destructive or bulky data changes: clean (12-line CSV seed).

## Findings & Resolution

### Blocking
None.

### Should-fix
None.

### Nits (resolved in follow-up commit)
1. Updated model-level `description` for `openpublica_jurisdiction_crosswalk` in `dbt_project/models/marts/_schema_meeting_openpublica.yml` to mention `openpublica_government_override` first.
2. Noted `dbt seed -s openpublica_government_override` in the Refresh snippet in `web_docs/docs/data-sources/openpublica.md`.
3. `relationships` test on `government_id -> stg_openpublica__governments` intentionally left out so an upstream government removal does not break seed tests.

## Verification
- `pg_temp` verification on `open_navigator`: 11/11 valid `jurisdiction_id` (`is_government = true`), 11/11 valid `government_id`, **757 / 757 matched (0 unmatched)** (`exact_name`: 742, `override`: 11, `suffix_stripped`: 4).
- `python -m models.odcs --check` — 182 ODCS v3.1.0 contracts and ODPS v1.0.0 product current and valid.
