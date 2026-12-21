# navigator-dagster

Standalone local [Dagster](https://dagster.io/) + `dagster-dbt` project for `open-navigator`.

It is kept separate from the root `uv` workspace so Dagster/dbt pins never conflict with the main application environment (matching `dbt_project/`).

## Quick start

```bash
cd orchestration/dagster
uv sync --extra dev

# Ensure dbt_project/target/manifest.json exists
# (if not, run `dbt parse` inside ../../dbt_project)

export DAGSTER_HOME="$(pwd)/.dagster_home"
mkdir -p "$DAGSTER_HOME"
uv run dagster dev -h 127.0.0.1 -p 3100
```

Open http://127.0.0.1:3100 to browse dbt model lineage, trigger partial rebuilds, and run nightly jobs manually.

All Dagster schedules default to **STOPPED** so they do not double-run alongside the active `systemd` user timers.

See `web_docs/docs/development/dagster-orchestration.md` for full documentation.
