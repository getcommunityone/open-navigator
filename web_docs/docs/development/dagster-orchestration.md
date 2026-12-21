# Local Dagster (`dagster-dbt`) orchestration

`orchestration/dagster/` adds an optional, local [Dagster](https://dagster.io/) UI for `open-navigator` powered by `dagster-dbt` (issue #5027). It runs entirely against the local Postgres warehouse and `dbt_project/` without requiring cloud infrastructure or Airflow.

## Why it is standalone

Just like `dbt_project/`, `orchestration/dagster/` has its own `pyproject.toml` and virtual environment so Dagster and dbt dependency pins never conflict with the root `uv` workspace.

## Setup and launch

`./start-all.sh` starts the local Dagster UI automatically on port `3100` (logs in `logs/dagster.log`; pass `--no-dagster` to skip it, and stop it with `./stop-all.sh`). On the first run, it installs `orchestration/dagster/.venv` via `uv sync --extra dev`.

To run Dagster by itself:

```bash
cd orchestration/dagster
uv sync --extra dev

# Dagster reads dbt_project/target/manifest.json directly.
# If it does not exist yet, run `dbt parse` inside ../../dbt_project first.

export DAGSTER_HOME="$(pwd)/.dagster_home"
mkdir -p "$DAGSTER_HOME"
uv run dagster dev -h 127.0.0.1 -p 3100
```

Open `http://127.0.0.1:3100` in your browser.

## What you get in the UI

- **Model-level dbt lineage:** `open_navigator_dbt_assets` loads `dbt_project/target/manifest.json` natively via `dagster-dbt`, grouping assets by warehouse layer (`dbt_seeds`, `dbt_snapshots`, `dbt_staging_*`, `dbt_marts_*`, etc.).
- **Partial rebuilds:** select any model (or upstream/downstream slice) in the asset graph and click **Materialize** to run `dbt build` on just that selection.
- **Nightly pipeline assets:** wraps the existing CLI entrypoints with dependency edges matching the overnight flow:
  - `gemini_free_daily` (`llm.gemini.free_daily` → `llm.claude.load_pass2 --pass1-unread`)
  - `openpublica_nightly_pull` (`ingestion.openpublica.load --nightly` → `ingestion.openpublica.speaker_names`)
  - `openpublica_nightly_dbt` (`hosting.openpublica_nightly_build`)
  - `topic_nightly` (`hosting.topic_nightly`)
  - `coverage_report` (`core_lib.coverage_report --send`)
- **Dry-run support:** set `OPEN_NAVIGATOR_DRY_RUN=1` or pass `dry_run: true` in an asset's launchpad config to test wiring without running writes or model calls.

## Environment variables

| Variable | Default | Purpose |
|---|---|---|
| `OPEN_NAVIGATOR_REPO_ROOT` | Auto-detected above `orchestration/dagster` | Checkout root where CLI modules run |
| `OPEN_NAVIGATOR_DBT_PROJECT_DIR` | `<repo>/dbt_project` | Path to `dbt_project/` and `profiles.yml` |
| `OPEN_NAVIGATOR_PYTHON` | `<repo>/.venv/bin/python` | Python executable used for nightly CLI modules |
| `OPEN_NAVIGATOR_DRY_RUN` | unset | When `1`, logs commands without executing them |

## Migrating from `systemd` timers

All four Dagster schedules default to `STOPPED` so running `dagster dev` will **not** double-run jobs alongside the active `systemd` user timers:

| Dagster schedule | Cron | Timezone | Replaces |
|---|---|---|---|
| `gemini_free_daily_schedule` | `30 0 * * *` | `America/Los_Angeles` | `gemini-free-daily.timer` |
| `openpublica_nightly_schedule` | `0 3 * * *` | `America/Chicago` | `openpublica-nightly.timer` (+ `openpublica-nightly-dbt.service`) |
| `topic_nightly_schedule` | `30 5 * * *` | `America/Chicago` | `topic-nightly.timer` |
| `coverage_report_schedule` | `30 7 * * *` | `America/Chicago` | `coverage-report.timer` |

To hand a job over to Dagster, disable its `systemd` timer (`systemctl --user disable --now <unit>.timer`) before toggling the schedule on in the Dagster UI. Keep the `systemd` timer as the source of truth until you want Dagster's daemon running continuously.

## Tests

```bash
cd orchestration/dagster
uv run pytest
```
