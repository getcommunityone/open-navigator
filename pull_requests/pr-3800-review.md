---
pr: 3800
branch: fix/1189-hf-deploy-workflow-local-only
title: "fix(deploy): HF deploy workflow stops unless deploying without maps on purpose"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: coordinator (cloud worker 4)
verdict: approve
---

# PR Review: fix(deploy): HF deploy workflow stops unless deploying without maps on purpose

## Summary
The Hugging Face deploy workflow could not ship census maps, because the map JSON comes from `data/cache` parquet that a runner never has (run 45920806160). This PR takes the issue's stated fallback. It drops the `push: deploy` trigger and adds a first `local-only` job that fails a manual run unless the new `deploy_without_maps` input is ticked; in that case it sets `HF_DEPLOY_ALLOW_NO_MAP_DATA=1` and ships gray maps on purpose. The docs now say production deploys run locally. `hf repo create` was already replaced in #1118. Merging deploys nothing, because the workflow only runs by hand. Verdict: approve.

## Scope of Change
- Files changed: 2 (+46 / -4)
- Areas touched: ci, web_docs
- Commits: 1, fix(deploy): HF deploy workflow stops unless deploying without maps on purpose
- Range reviewed: `origin/main..fix/1189-hf-deploy-workflow-local-only`

## CI Status
| Check | Status |
|---|---|
| Required checks | see the PR's Checks tab on the head commit (reviewed while running) |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean. The secrets are still read from `secrets.*`, and the input value reaches the shell through `env`, not `${{ }}` inside `run:`.
- Fabricated data: clean.
- Personal data: clean.
- Destructive data changes: none.

## Strengths
- It fails early, before the reusable CI workflow runs, with a message that says what to do.
- The no-maps escape hatch is kept, and it is explicit: `required: true`, `default: false`.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- Publishing a copy of the map data (a Hugging Face dataset or release asset) would let the workflow deploy maps. That is a new outside data source and the owner's call, so it is not done here.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | `fix/1189-…`, `Closes #1189` |
| Conventional Commits | ✅ | |
| No fabricated data | ✅ | |
| Docs | ✅ | `web_docs/docs/deployment/huggingface-spaces.md` |
| Tests | n/a | workflow-only change; the YAML parses (`yaml.safe_load`); not run, because a run publishes to Hugging Face |

## Test Coverage
The workflow was not executed: a run would deploy. The YAML loads, and `needs:` on a reusable-workflow job is valid GitHub Actions syntax.

## Verdict
approve. Merge when the required checks are green.
