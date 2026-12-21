---
pr: 5030
branch: feat/5027-dagster-dbt-orchestration
title: "feat(orchestration): add standalone Dagster (dagster-dbt) setup"
author: jcbowyer
reviewed_at: 2026-12-20
reviewer: coordinator
verdict: approve-with-nits
---

# PR Review: feat(orchestration): add standalone Dagster (dagster-dbt) setup

## Summary
Adds an isolated, standalone local Dagster (`dagster-dbt`) project under `orchestration/dagster/` with native `dbt_project/target/manifest.json` lineage, partial `dbt build` support, wrappers for the existing nightly CLI jobs, unit tests, and developer docs (`web_docs/docs/development/dagster-orchestration.md`). All four Dagster schedules default to `STOPPED`, so nothing double-runs alongside the active `systemd` user timers. Verified with 4 passing unit tests and a full load of the real 19.7 MB `manifest.json` (998 total assets, zero collisions or self-dependencies). Verdict: `approve-with-nits`.

## Scope of Change
- Files changed: 11 (+781 / -0, excluding `orchestration/dagster/uv.lock`)
- Areas touched: orchestration / web_docs
- Commits: `4be709dfd feat(orchestration): add standalone Dagster (dagster-dbt) setup (#5027)`
- Range reviewed: `5d4dd293cb72f3606b7656cabe5d7c78750c3ca2..4be709dfd51d13dd643c0e03f6ae9cdf8aa7b319`

## CI Status
| Check | Status |
|---|---|
| Detect Docker-relevant changes | Queued at review time |
| Analyze (actions / javascript-typescript / python) | Queued at review time |
| PR conventions | Queued at review time |
| Trusted author | Queued at review time |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** clean (pre-commit `Detect hardcoded secrets` and `detect private key` passed; no credentials or `.env` values committed).
- **Fabricated data:** clean (no `api/` or `web_app/src/` served paths modified).
- **Personal data / Privacy and data ethics:** clean.
- **Nonprofit and neutral:** clean.
- **Destructive or bulky data changes:** clean (`.venv/` and `.dagster_home/` are gitignored; no `data/cache/` or warehouse tables modified).

## Strengths
- Keeps Dagster/dbt pins cleanly isolated from the root `uv` workspace, matching `dbt_project/`.
- Handles `open-navigator`'s `bronze_*` source/model overlap cleanly via external `AssetSpec` stubs under `source/...`, verified against the real 998-asset manifest.
- Gracefully imports in CI and fresh checkouts where `manifest.json` and `profiles.yml` are absent.
- Schedules default to `DefaultScheduleStatus.STOPPED` to prevent accidental double-runs alongside `systemd` timers.

## Findings
No blocking or should-fix findings.

### Nits
- `orchestration/dagster/src/navigator_dagster/nightly_assets.py`: logs via `context.log` rather than `loguru`; appropriate here so subprocess output streams directly into Dagster compute logs.
- `web_docs/docs/development/dagster-orchestration.md`: optional YAML frontmatter can be added if the docs site navigation needs a custom sidebar label or order.
