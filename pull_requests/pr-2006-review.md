---
pr: 2006
branch: fix/885-load-assign-questions
title: "fix(batch-jobs): attach new decisions to policy questions and rebuild question marts on Load"
author: jcbowyer
reviewed_at: 2026-12-06
reviewer: subagent and coordinator
verdict: approve
---

# PR Review: fix(batch-jobs): attach new decisions to policy questions and rebuild question marts on Load

## Summary
PR #2006 wires local policy-question embedding, centroid assignment, and question-mart dbt rebuilds into the end of the Load tab pipeline so newly loaded decisions attach to existing policy questions and refresh `public.question_instance` and `public.policy_question` rollups. It adds `llm.policy_questions.db.local_warehouse_url()` (matching promotion and the analysis loader so Load steps can never resolve to `NEON_DATABASE_URL`), adds `--embed`, `--local-warehouse`, and `--result-json` CLI support to `assign_instances` (and `--local-warehouse` / `--result-json` to `embed_instances`), leaves below-threshold and new-theme decisions unassigned with drill-down items rather than forcing them into a wrong question, and updates the Load tab UI, API metadata, unit tests, and `web_docs/docs/development/batch-load-tab.md`. All four mandatory scans are clean, all review findings are resolved or tracked (#2007), and all Done-When checks on #885 are met.

## Scope of Change
- Files changed: 13 (+950 / -81, excluding generated files)
- Areas touched: packages (`llm`, `hosting`) / api / web_app / web_docs / tests
- Range reviewed: `5f4664a1..HEAD` (including review follow-up hardening)

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** clean — no API keys, passwords, tokens, or hardcoded DSNs (`local_warehouse_url()` refuses fallback to `NEON_DATABASE_URL`); `deployment_step_result` also passes `detail` through `redact_secrets()`.
- **Fabricated data in a served path:** clean — no hardcoded/placeholder figures in `api/` or `web_app/src/`.
- **Personal data & privacy ethics (`AGENTS.md`, #1080):** clean — drill-down details (`_unassigned_detail`) include only public government jurisdiction/state, decision headline/statement, similarity score, and theme; no private person PII or minors.
- **Destructive or bulky data changes:** clean — no deletions under `data/cache/`, no raw dumps, no DDL changes outside existing bronze tables.

## Strengths
- Enforces the local-warehouse invariant (`OPEN_NAVIGATOR_DATABASE_URL`, else `NEON_DATABASE_URL_DEV`; never `NEON_DATABASE_URL`) and verifies parity across `llm.policy_questions.db`, `promote_to_c1_event`, and `load_analysis_cache_to_bronze`.
- Keeps Load runs LLM-free by embedding locally and assigning via stored centroids, leaving `below_threshold` and `new_theme` decisions explicitly unassigned with actionable drill-down reasons and advice.
- Reuses existing orchestrator patterns (`--result-json` atomic writes, `dbt-*` prefix auto-capturing `run_results.json` and logging `DBT_PROFILES_DIR`, `STEP_DEFS` sync test between `run_deployment.py` and `api/routes/deployments.py`).
- Records a dated contract note on #885 and updates `web_docs/docs/development/batch-load-tab.md` in the same PR.

## Findings

### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (resolved in follow-up commit or tracked)
1. **Resolved — `assign_instances.py` centroid `IS NOT NULL` filter:** Added `where centroid is not null` to the `bronze.bronze_question_centroid` SELECT so nullable centroid rows cannot crash `np.vstack`.
2. **Resolved — `assign_instances.py` vector dimension guard:** Added explicit dimension check before `cl.nearest_centroid`, raising `IncompatibleEmbeddingError` (mapped to `reason="incompatible_embedding"` in the step result JSON) with a unit test covering mixed-dimension inputs.
3. **Tracked as #2007 (`action-item`) — Curated featured question centroids & `stg_question_instance` deduplication:** Logged #2007 to populate centroids for `curated_policy_questions.csv` and deduplicate `stg_question_instance` on `instance_id` across `bronze_question_instance` and `curated_question_instance`.

### 🔵 Nits / suggestions
- **Resolved:** `api/routes/deployments.py:deployment_step_result` now passes `detail` through `redact_secrets()`, and `web_app/src/utils/stepCounts.ts` comment updated to reflect three dbt Load steps.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Pass | Branch `fix/885-load-assign-questions`; `Closes #885`; dated contract note on #885; follow-up logged as #2007 |
| Conventional Commits | Pass | Conventional Commit messages with Co-authored-by trailer |
| No fabricated data | Pass | Scan clean |
| New Python in `packages/` | Pass | All changes under `packages/llm/` and `packages/hosting/` |
| dbt for transformations | Pass | Question marts rebuilt via `dbt run --select stg_question_instance+` |
| Docs | Pass | `web_docs/docs/development/batch-load-tab.md` updated in the same PR |
| Tests | Pass | 71 targeted backend tests + 726 package tests + 4 frontend unit tests passed locally |

## Verdict
**`approve`** — All Done-When checks on #885 are satisfied, review findings are resolved or tracked (#2007), and local checks pass. Ready to merge once required CI checks are green on the latest commit.
