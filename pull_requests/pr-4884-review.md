---
pr: 4884
issue: 4740
verdict: approve
blocking: 0
major: 0
minor: 0
nits: 0
date: 2026-12-20
---

# PR #4884 Review: feat(ingestion): catalog archive.org Community Media items into bronze

## Four scans (`origin/main..HEAD`)

- **Secrets:** clean (pre-commit hook passed).
- **Fabricated data in a served path:** none (dry-run by default; real archive.org scrape API metadata only).
- **Personal data:** none (government channel metadata only).
- **Destructive data changes:** none (adds a staging view and metadata-only catalog CLI; no deletes).

## Findings

No blocking, major, minor, or nit findings. `catalog.py` identifies as `open-navigator` (`core_lib.http.USER_AGENT`), paces requests sequentially, stops immediately on HTTP 403/429, saves resumable cursors under `data/cache/internet_archive/`, and downloads no media.

## Verification

- `pytest packages/ingestion/tests/test_internet_archive_catalog_4740.py -q`: 49 passed in 0.18s.
- `ruff check packages/ingestion/src/ingestion/internet_archive/ packages/ingestion/tests/test_internet_archive_catalog_4740.py`: All checks passed.
- `python -m hosting.dbt_guard -- build --select stg_bronze_internet_archive_item`: `PASS=2 WARN=0 ERROR=0` (creates `staging.stg_bronze_internet_archive_item`).
- Existing 470,003 rows in `bronze.bronze_internet_archive_item` were preserved without re-downloading.
