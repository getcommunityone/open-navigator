---
pr: 5038
branch: feat/5037-start-all-dagster
title: "feat(orchestration): start local Dagster UI from start-all.sh"
author: jcbowyer
reviewed_at: 2026-12-20
reviewer: coordinator
verdict: approve
---

# PR Review: feat(orchestration): start local Dagster UI from start-all.sh

## Summary
Wires the standalone local Dagster (`dagster-dbt`) UI into `./start-all.sh` (port `3100`, `--no-dagster` opt-out, optional `required=0` health check, `logs/dagster.log`, tmux window `Dagster`, first-run `uv sync --extra dev`) and cleans up port `3100` in `./stop-all.sh`. Updates `web_docs/docs/development/dagster-orchestration.md`. Syntax checks pass cleanly. Verdict: `approve`.

## Scope of Change
- Files changed: 3 (+51 / -8)
- Areas touched: scripts (`start-all.sh`, `stop-all.sh`), `web_docs`
- Commits: `5a8a0dba1 feat(orchestration): start local Dagster UI from start-all.sh (#5037)`
- Range reviewed: `3d1ba0ccf..5a8a0dba1`

## CI Status
| Check | Status |
|---|---|
| Documentation Build / PR conventions / Trusted author / CodeQL | Pending at review time |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** clean.
- **Fabricated data:** clean.
- **Personal data / Privacy and data ethics:** clean.
- **Nonprofit and neutral:** clean.
- **Destructive or bulky data changes:** clean (`stop_stale_processes` stays scoped to processes whose cwd is inside the repo).

## Strengths
- Follows the exact same non-blocking optional-service pattern as Docs in `start-all.sh`.
- Graceful fallback when `uv` is missing or `uv sync` fails so API and web app always come up.
- Uses `START_ALL_DAGSTER_PORT` override matching `START_ALL_API_PORT` / `START_ALL_WEB_PORT` / `START_ALL_DOCS_PORT`.

## Findings
None.
