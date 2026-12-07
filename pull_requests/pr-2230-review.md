---
pr: 2230
branch: feat/2225-deflock-alpr-cameras
title: "feat(deflock): land DeFlock's license plate reader cameras as a dbt source"
author: jcbowyer
reviewed_at: 2026-12-07
reviewer: coordinator (Claude Code), after the github-actions heuristic review
verdict: approve-with-nits
---

# PR Review: feat(deflock): land DeFlock's license plate reader cameras as a dbt source

## Summary
Adds `python -m ingestion.deflock.cameras`, which downloads DeFlock's published ALPR camera GeoJSON (OpenStreetMap-derived,
ODbL) and upserts `bronze.bronze_deflock_alpr_camera`, one row per OSM element. The table is declared as a dbt source
with column docs and freshness, and the `stg_deflock_alpr_camera` view types it. It works: a live load put 148,183
cameras in the local warehouse, a re-run was idempotent, and the dbt build and freshness check pass. The automated
review's only 🔴 was a dummy credentialed URL in a test. It was fixed by dropping the user and password. Verdict:
approve-with-nits.

## Scope of Change
- Files changed: 7 (+~570 / -0), plus this review
- Areas touched: packages, dbt_project, web_docs
- Commits:
  - 7084041d feat(deflock): land DeFlock's license plate reader cameras as a dbt source
  - 6f3e3047 Merge remote-tracking branch 'origin/main'
  - 3832d865 docs(pr-2230): auto-write rubric review [skip review]
  - (this commit) test URL without credentials + this review
- Range reviewed: `53a28276..HEAD`

## CI Status
| Check | Status |
|---|---|
| Frontend Build | pass |
| Documentation Build | pass |
| Backend Tests | pass |
| API Types | pass |
| PR conventions | pass |
| Docker Build Test | skipped (no Docker changes) |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** the heuristic matched `postgresql://u:p@ep-prod.neon.tech/db` in `test_deflock_cameras.py`, a made-up URL
  used to prove Neon variables are never read. It isn't a real credential. The URL now has no user or password, and the test still passes.
- **Fabricated data in a served path:** clean. No `api/` or `web_app/` change. The counts in the docs page came from
  a live query of the first load.
- **Personal data / privacy:** clean. Cameras are fixed public infrastructure, and `operator` names agencies or
  businesses. The scraper makes one download per run as `open-navigator`. deflock.org's robots.txt allows `*` (its
  `ai-train=no` signal doesn't apply), and the data host serves no robots.txt. There's no login or block evasion,
  and an HTTP error stops the run (`raise_for_status`).
- **Destructive / bulky:** clean. No deletes, nothing large committed (the cache lives in `data/cache/deflock/`, which is gitignored),
  and the bronze table is created only if it doesn't exist.

## Strengths
- Upsert keeps `first_seen_at` and moves `last_seen_at`, so cameras removed upstream stay as `is_listed = false`.
- Truncated-download guard (under half of the last load is refused unless `--force`), copied from the facility inventory loader.
- Shape check stops the run with a clear message if DeFlock renames `osmType`/`osmId`.
- Every row keeps its OSM id, and staging builds `osm_url`. That carries the source forward and meets the ODbL credit.
- All typing is in dbt. Python only lands the raw JSONB.

## Findings
### 🔴 Blocking (Critical)
None. (The heuristic's secret hit is fixed above.)

### 🟡 Should fix (Important, non-blocking)
None.

### 🔵 Nits / suggestions (Minor)
- `dbt_project/models/staging/_staging.yml` (bronze_deflock_alpr_camera): source freshness warns after 14 days, but
  no scheduled job runs the loader yet. Freshness will start warning on 2026-12-20 unless the loader is added to
  the nightly crawl or the plan for #2229 schedules it.
- `packages/ingestion/src/ingestion/deflock/cameras.py`: the `.gz` URL is served with `Content-Encoding: gzip`, so httpx
  decodes it and the cache holds plain GeoJSON. That's correct, but if DeFlock ever serves raw gzip bytes, the
  parse would fail with `FeedError("not JSON")`. It fails loudly, not silently, so this is acceptable.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | yes | #2225 has all four parts; branch `feat/2225-...`; `Closes #2225`; follow-up #2229 |
| Conventional Commits | yes | co-author trailer present |
| No fabricated data | yes | scan clean |
| New Python in `packages/` | yes | `python -m ingestion.deflock.cameras`; nothing in `scripts/` |
| dbt for transformations | yes | JSONB extraction is in `stg_deflock_alpr_camera` |
| Naming | n/a | no `public` model yet; `state_code`/`state` come with #2229 |
| Keys | n/a | bronze PK (`osm_type`, `osm_id`); nothing in `public` |
| Calendar years | n/a | `startDate` is left in the raw JSONB and not typed |
| Docs | yes | `web_docs/docs/data-sources/deflock-alpr-cameras.md`, kebab-case, frontmatter |
| Telemetry and logging | yes | loguru |
| Tests | yes | 6 unit tests (parse, shape change, dedupe, upsert SQL, truncation, Neon) |
| Shared libraries | yes | new module only; ingestion tests run locally and in Backend Tests |

## Test Coverage
Unit tests cover parsing, shape-change refusal, dedupe on the OSM key, upsert semantics, the truncation guard and Neon
isolation. Run locally: pytest (deflock + epoch tests, 13 passed), ruff clean, a live load plus an idempotent re-run,
`dbt build --select stg_deflock_alpr_camera` (PASS=18), source freshness pass, and
`dbt ls --select stg_deflock_alpr_camera+` (no downstream models).

## Verdict
**approve-with-nits.** Nothing blocks the merge. The freshness-schedule nit belongs with #2229.
