---
pr: 4888
issue: 4885
verdict: approve
blocking: 0
major: 0
minor: 0
nits: 0
date: 2026-12-20
---

# PR #4888 Review: feat(dbt): add int_internet_archive_meeting model and 3-uploader seed

## Four scans (`origin/main..HEAD`)

- **Secrets:** clean (pre-commit hook passed).
- **Fabricated data in a served path:** none (all rows come from `bronze.bronze_internet_archive_item`).
- **Personal data:** none (government channel metadata only).
- **Destructive data changes:** none.

## Findings

No blocking, major, minor, or nit findings. The 3-row seed is narrowly scoped to `City of Tuscaloosa`, `ATL26`, and `FGTV`, matches on YouTube ID before uploader seed, and filters to real government meetings (catching both `Zoning Committeet Meeting` and `Tuscaloosa Community Development Meeting`).

## Verification

- `python -m hosting.dbt_guard -- build --select internet_archive_uploader_jurisdiction int_internet_archive_meeting`: `PASS=12 WARN=0 ERROR=0` (470,003 rows).
- Rebuild after regex refinement: `PASS=8 WARN=0 ERROR=0`.
- Captions check across all 58 matched government meetings since `2026-11-20` on archive.org: `0` have `.srt`/`.vtt`/`asr` caption files yet (cached locally under `data/cache/internet_archive/captions/`).
