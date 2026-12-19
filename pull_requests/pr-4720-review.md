---
pr: 4720
branch: feat/2928-co-district-boundaries
title: "feat(ingestion): add CO DOLA special-district boundary loader (#2928)"
author: jcbowyer
reviewed_at: 2026-12-19
reviewer: reviewer (read-only swarm agent)
verdict: approve-with-nits
---

# PR Review: feat(ingestion): add CO DOLA special-district boundary loader (#2928)

## Summary
Adds `packages/ingestion/src/ingestion/special_districts/__init__.py` (+1), `boundaries.py` (+288) implementing the contracted `bronze.bronze_special_district_boundary` loader for Colorado (`--state CO`, DOLA `dlall.zip`), unit tests in `packages/ingestion/tests/test_special_district_boundaries_2928.py` (+67), and loader status notes in `web_docs/docs/development/special-district-boundaries-survey.md` (+7). Leaves WA/TX loaders, dbt `special_district_boundary`, and `zip_jurisdiction_overlap` open (`Refs #2928`).

## Scans
- **Secrets / Fabricated data / Neutrality / Destructive changes / Owner gates:** Clean. Purely additive `CREATE TABLE IF NOT EXISTS` + `INSERT ... ON CONFLICT DO UPDATE`; synthetic test fixtures only; no Terraform, paid compute, or external publish.
- **Scraping & HTTP politeness (`AGENTS.md`):** Clean. HTTPS-only download with `core_lib.http.USER_AGENT`, stops on `403`/`429`, reads shapefile streams directly from the ZIP without extracting to disk.
- **Privacy and data ethics:** Clean. Reads only `lgid`/`gid`, `lgname`, and `lgstatusid`; drops all DBF mailing-address and contact fields.
- **Contract & conventions:** Clean. Matches #2928 bronze contract (`PK (source, source_feature_id)`, `geometry(MultiPolygon, 4269)` + GIST index). Branch `feat/2928-co-district-boundaries` (slug 22 chars), `Refs #2928`, Jira Attributes table (`CIV (#2870)` / `CIV-2.2 (SCRUM-1591)` / `SCRUM-1809`), `jcbowyer`, docs updated in same PR, no overlap with open PR #4719 or `origin/main`.

## Verification
- Full diff, open PR list, and `origin/main` duplicate check inspected directly.
- Author reported `pytest` (`5 passed`), `ruff check` (`All checks passed!`), and live PostGIS load (`3,772/3,772` valid SRID 4269 MultiPolygons; `2,555/3,772` = 67.7% exact normalized name match against 3,157 Census CO districts).
- Wait for CI checks to finish green before merging.

## Findings

### Blocking
None.

### Should fix
- `packages/ingestion/src/ingestion/special_districts/boundaries.py`: **addressed in follow-up commit** — fixed `_CORP_SUFFIX_RE` to `r"(?:\b(?:no|number)\s*\.?|#)\s*(\d+)\b"` with `\1` replacement and added `#2` unit test.
- `packages/ingestion/src/ingestion/special_districts/boundaries.py`: **addressed in follow-up commit** — wrapped `ST_CollectionExtract(ST_MakeValid(...), 3)` in `ST_Multi(...)` before casting `::geometry(MultiPolygon, 4269)`.

### Nits
- `boundaries.py`: **addressed in follow-up commit** — deduplicates `source_feature_id` with warning before upsert.
- Treating `lgstatusid = None` as active is implicit; revisit if future DOLA snapshots carry non-active NULL rows.
- Record CO DOLA's licence/terms in `special-district-boundaries-survey.md` and register `bronze_special_district_boundary` in `dbt_project/models/staging/_staging.yml` when adding the dbt `special_district_boundary` mart under `#2928`.
