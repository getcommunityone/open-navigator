---
pr: 4891
issue: 4889
verdict: approve
blocking: 0
major: 0
minor: 0
nits: 0
date: 2026-12-20
---

# PR #4891 Review: feat(meetings): serve archive.org Community Media meetings in public, API, and town pages

## Four scans (`origin/main..HEAD`)

- **Secrets:** clean (pre-commit hook passed).
- **Fabricated data in a served path:** none (`has_transcript=false`, `summary_status='none'` honestly reflect zero captions found on archive.org for these items).
- **Personal data:** none (government channel metadata only).
- **Destructive data changes:** none (adds a new gold mart, public view, `NON_SERVING` entry, API endpoint, and town UI section).

## Findings

No blocking, major, minor, or nit findings. Every contract, test, and neutrality/honesty requirement is met cleanly.

## Verification

- `python -m hosting.dbt_guard -- build --select meeting_internet_archive`: `PASS=8 WARN=0 ERROR=0` (6,610 rows).
- `python -m hosting.dbt_guard -- run-operation publish_public_serving`: published 219 public views including `public.meeting_internet_archive`.
- `python -m models.odcs --write && --check --dbt-dir .../dbt_project`: `219 ODCS v3.1.0 contracts and their ODPS v1.0.0 data products are current and valid`.
- `pytest tests/test_api_internet_archive_meetings_4889.py -q`: 2 passed.
- `ruff check api/routes/internet_archive_meetings.py tests/test_api_internet_archive_meetings_4889.py`: All checks passed.
- `web_app`: `npx tsc --noEmit && npm run build`: passed (`✓ built in 12.64s`).
