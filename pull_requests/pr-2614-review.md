---
pr: 2614
branch: feat/2612-parcel-boundaries-pmtiles
title: "feat(parcels): parcel boundaries near chosen sites, small PMTiles maps, licence tracking"
author: jcbowyer
reviewed_at: 2026-12-08
reviewer: coordinator (Claude), against .claude/review-rubric.md
verdict: approve-with-nits
---

# PR Review: feat(parcels): parcel boundaries near chosen sites, small PMTiles maps, licence tracking

## Summary

Adds small-area parcel boundary download (`scrapers.parcels.geometry`), a tippecanoe PMTiles step with a licence
gate and a public field allowlist (`scrapers.parcels.tiles`), a 51-row statewide parcel source list
(`scrapers.parcels.sources`), an Alabama-style county gaps tool (`scrapers.parcels.gaps`), and licence fields on
county seeds and the batch manifest. Nothing loads to Neon or Databricks; no dbt, API or UI changes. All required
checks are green on `9d24954`. Approve with nits: the licence data is all `unknown` until someone reads each source's
terms, which is intended, and two follow-ups are noted below.

## Scope of Change

- Files changed: 13 (+1262 / -2, including the auto-written review)
- Areas touched: packages (scrapers), web_docs, .gitignore
- Commits:
  - e276480 feat(parcels): parcel boundaries near chosen sites, small PMTiles maps, licence tracking
  - 89ad4bc fix(parcels): commit the statewide parcel source list (ignored by *.csv)
  - 9d24954 chore(gitignore): keep parcel seed CSVs in git
  - 94a2d24, 4843620 docs(pr-2614): auto-write rubric review (CI)
- Range reviewed: `5b73545..4843620`

## CI Status

| Check | Status |
|---|---|
| Backend Tests (Python) | ✅ (first run failed: seed CSV was git-ignored; fixed in 89ad4bc) |
| Frontend Build | ✅ |
| Documentation Build | ✅ |
| API Types | ✅ |
| PR conventions | ✅ |
| CodeQL / Analyze | ✅ |
| Docker Build Test | skipped (no Docker changes) |

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: clean.
- Fabricated data in a served path: none; no served path changed. Numbers in the docs page (20/7/20/4 states, 32 of
  67 Alabama counties) come from the cited NSGIC 2025 summary and the OpenAddresses tree read on 2026-12-08.
- Personal data: owner names can land in the local GeoJSON (bronze-like local cache, allowed). The public tile build
  strips to `parcel_id`, `situs_address`, `acreage`; tested in `test_public_copy_drops_owner`.
- Privacy / scraping: new geometry requests identify as `open-navigator`, pause between pages, and stop on 403/429
  (tested). No login, proxies or bot-check bypass.
- Destructive or bulky: none; the seed CSV is 51 rows.

## Strengths

- Licence gate fails closed: no sidecar or anything but `republish_allowed: yes` blocks `--public`.
- Geometry is opt-in by place (`--around`, `--points-csv`, or a `--where`); a whole-layer pull needs `--whole-layer`.
- Tests mock HTTP and need no network.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

- `extract_parcel_attributes.py` `_request_page` (pre-existing, not changed here) retries 403/429 up to 5 times and
  sends no `open-navigator` User-Agent. Verified by reading the function. Filed as #2615.

### 🔵 Nits / suggestions (Minor)

- `seeds/state_parcel_sources.csv`: statewide URLs were copied from the two cited pages and not opened in this session;
  some may have moved. The docs page says so. Re-check a URL before using it.
- `.gitignore`: the new `!packages/scrapers/.../seeds/*.csv` line sits under the NTEE comment; cosmetic.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | #2612 has all four parts; branch `feat/2612-...`; `Closes #2612`; follow-up #2615 filed |
| Conventional Commits | ✅ | Co-author trailer on agent commits |
| No fabricated data | ✅ | |
| New Python in `packages/` | ✅ | `python -m scrapers.parcels.*` CLIs; nothing in `scripts/` |
| dbt for transformations | ✅ | No SQL logic in Python |
| Naming | ✅ | `state_code` and `state` both in the seed |
| Keys | n/a | No `public` models |
| Docs | ✅ | `web_docs/docs/development/parcel-boundaries-and-tiles.md`, frontmatter, sidebar entry |
| Telemetry and logging | ✅ | loguru |
| Tests | ✅ | 14 new tests |
| Shared libraries | ✅ | Full Backend Tests suite green (5,014 passed on the earlier run, now all green) |

## Test Coverage

Bounding box maths; pagination with WGS84 GeoJSON parameters and User-Agent; stop on 403 and 429 after one request;
de-duplication across overlapping sites; sidecar contents; points CSV parsing; CLI refusal of an unfiltered pull;
public field allowlist; licence gate (cleared, uncleared, missing sidecar); tippecanoe command shape; seed list
completeness; gaps logic. Not tested: a real tippecanoe run (not installed in CI) and live county endpoints.
Run locally in an isolated venv: 14 passed; `ruff check` and `ruff format` clean on new files.

## Verdict

**approve-with-nits**. Ready to merge; #2615 tracks the pre-existing retry behaviour.
