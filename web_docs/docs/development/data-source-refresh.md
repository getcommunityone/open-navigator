---
title: Data source refresh (design)
description: Re-download and reload a public data source from the batch-jobs page, with server-side safety gates (#1623).
---

# Data source refresh

**Issue:** #1623 · **Status:** design approved 2026-12-02

## Why

After the 2026-11-30 bronze drop ([incident](./bronze-drop-incident-2026-11-30.md)) and the failed 2026-11-27 cold-storage
move (#1620), the raw LocalView, OpenStates and TPC caches are gone. Refreshing a source today means hand-running CLI
modules with the right environment guards. Only the YouTube pipeline and deployments can be launched from
`/admin/batch-jobs`. This adds a safe "refresh this source" control.

## Approach

A new **Data sources** job type, modelled on the deployment job (`api/routes/deployments.py`): background job, status
file, dry-run first, an environment switch that gates real launches. It is kept separate from the YouTube pipeline steps
on purpose: those carry YouTube-specific behaviour (VPN waits, caption retries) that a source refresh must not inherit.

Rejected: adding refresh steps to the YouTube pipeline (mixes unrelated jobs); a cron-only refresh (no operator control).

## Components

### 1. Registry — `packages/ingestion/src/ingestion/sources/registry.yaml`

One entry per source. The registry is the only thing to edit to add a source.

| Field | Type | Meaning |
|---|---|---|
| `key` | string | URL-safe id, e.g. `openstates` |
| `label` | string | shown on the page |
| `bronze_tables` | list of string | tables the load fills; their row counts are shown |
| `download_cmd` | list of string | argv run first (python `-m` module form), or empty when the load fetches itself |
| `load_cmd` | list of string | argv run after a successful download |
| `cost_class` | `free` \| `needs_vpn` \| `needs_key` \| `billed` | `billed` is never launchable from the page |
| `expected_gb` | number | disk the refresh may write; checked against free space |
| `docs_url` | string | where the source comes from |

Initial entries:

- **TPC:** `ingestion.tpc.finance --fetch` (downloads the public bundle, then loads).
- **LocalView:** new `ingestion.localview.download`, then `ingestion.localview.events`.
- **OpenStates bills (`openstates`) and OpenStates officials (`openstates_officials`), load only:** `ingestion.openstates.bills` and `ingestion.openstates.officials`, read from the local
  `openstates` Postgres database (`OPENSTATES_DATABASE_URL`). Refreshing that database itself means restoring a monthly
  dump (`ingestion.openstates.download --postgres`), which overwrites it; that is out of scope here and tracked as a
  follow-up issue.

A loader in `packages/ingestion/src/ingestion/sources/registry.py` parses and validates the file into typed objects.

### 2. LocalView downloader — `python -m ingestion.localview.download`

Fetches the public LocalView meeting dataset (Harvard Dataverse, `doi:10.7910/DVN/NJTBEM`, via the Dataverse file
access API) into `data/cache/localview/`, the parquet files `ingestion.localview.events` already reads. There is no
automated downloader today (the legacy `scripts/` code only prints download instructions), so this is new code in
`packages/`. Identifies as `open-navigator`, skips files already present with the right size, and logs with loguru.

### 3. API — `api/routes/batch_job_sources.py`

- `GET /api/batch-jobs/sources` returns each source with `rows` (live `count(*)` per bronze table, `null` when the table
  is missing), `last_refresh_at`, `running`, and `blocked_reason`; plus `disk_free_gb` and `launch_enabled`.
- `POST /api/batch-jobs/sources/{key}/refresh?dry_run=true|false` returns the exact commands. With `dry_run=false` it
  starts a background job (status JSON + log under `data/cache/batch_jobs/sources/`), admin only.

### 4. Page — "Data sources" panel on `/admin/batch-jobs`

One row per source: label, cost label, rows per table (or "—" when missing), last refreshed, **Preview** (dry run, shows
the commands) and **Refresh**. Refresh is disabled with the server's `blocked_reason` shown. Counts come only from the
API; nothing is estimated.

## Safety rules (enforced on the server, not the page)

A launch is refused (HTTP 409, the reason in `detail`) when any of these holds:

1. `cost_class` is `billed`.
2. `SOURCES_ALLOW_LAUNCH` is not on (default off).
3. Windows `C:` (`/mnt/c`) has less than `SOURCES_MIN_FREE_GB` (default 30) plus the source's `expected_gb` free. WSL's
   disk lives on `C:`, so Linux `df` is not the measure.
4. Another source refresh is running.

Every command runs with the warehouse URL forced to the local database (`NEON_DATABASE_URL_DEV`, `NEON_DATABASE_URL`,
`NEON_DATABASE_URL_PROD` and `DATABASE_URL` all set to `OPEN_NAVIGATOR_DATABASE_URL`). A refresh never runs dbt: 315 of
397 models sit downstream of lossy or empty bronze sources (see the rebuild plan), so model rebuilds stay a deliberate,
separate step.

## Errors

A failed download stops the job before the load. The status file records the step, exit code and the last log lines;
the page shows them. A re-run starts from the download again; downloaders skip files already present.

## Tests

- Registry: every entry parses; keys unique; `cost_class` valid; commands are `-m` modules that exist.
- API: each refusal reason returns 409 with its reason; dry run builds the expected argv and env override; list counts
  come from a mocked connection. **No test connects to a real database or sets `TEST_PG_DSN`.**
- Page: the Refresh button is disabled and shows `blocked_reason` when the API reports one.

## How to add a source

A source is one entry in `packages/ingestion/src/ingestion/sources/registry.yaml`. No page or API change is needed.

1. Add an entry with these fields:
   - `key`: a short, URL-safe id, unique in the file (for example `openstates`).
   - `label`: the name shown on the page.
   - `bronze_tables`: the bronze tables the load fills. Their row counts are shown on the page.
   - `download_cmd`: the argv to fetch the raw files, in `-m module` form. Use `[]` when the load fetches itself.
   - `load_cmd`: the argv that loads the files, in `-m module` form. It runs after a successful download.
   - `cost_class`: see below.
   - `expected_gb`: the disk the refresh may write. It is checked against free space before launch.
   - `docs_url`: where the data comes from.
2. Pick the `cost_class` honestly:
   - `free`: public files with no key, no VPN and no per-run charge (all three current sources).
   - `needs_vpn`: the download only works through a VPN.
   - `needs_key`: the download needs a secret or API key.
   - `billed`: the run costs money per use. A `billed` source can never be launched from the page.
3. Run the registry test. It checks that every entry parses, keys are unique, the cost class is valid and the commands are real modules:

   ```bash
   python -m pytest packages/ingestion/tests/test_source_registry.py -q
   ```

## Operating it

- Launches are off until the API runs with `SOURCES_ALLOW_LAUNCH=1`. Preview (dry run) works either way.
- Before a launch the server checks free space on Windows `C:` (WSL's disk). It needs `SOURCES_MIN_FREE_GB` (default 30) plus the source's `expected_gb` free. Linux `df` does not show this.
- Each run writes its status file and log to `data/cache/batch_jobs/sources/`. The page reads the status from there.
