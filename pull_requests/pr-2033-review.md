---
pr: 2033
branch: fix/2007-curated-question-centroids
title: "fix(policy-questions): seed centroids for curated featured questions and deduplicate stg_question_instance"
author: jcbowyer
reviewed_at: 2026-12-06
reviewer: subagent and coordinator
verdict: approve
---

# PR Review: fix(policy-questions): seed centroids for curated featured questions and deduplicate stg_question_instance

## Summary

This PR fixes #2007 (follow-up from #885 / PR #2006). Curated featured policy questions with embedded exemplar decisions now receive L2-normalized unit centroids in `bronze.bronze_question_centroid` during both full re-clustering (`cluster_questions`) and incremental Load assignment (`assign_instances`), placed in the majority non-`__unthemed__` `coarse_theme` of their embedded exemplars. `assign_instances` skips decisions already mapped in `curated_question_instance.csv` or `public.question_instance`, and `stg_question_instance` deduplicates on `instance_id` with curated rows winning so `question_instance`'s primary key can never be violated. All review findings (1 blocking dimension-validation guard, 2 should-fix items, and 3 nits) were resolved and verified in the follow-up commit. Verdict: **approve**.

## Scope of Change
- Files changed: 7 (excluding this review file)
- Areas touched: packages/llm, dbt_project, tests, web_docs
- Range reviewed: `160c0ff0..HEAD`

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** clean.
- **Fabricated data in a served path:** clean (curated questions with 0 embedded exemplars are skipped honestly).
- **Personal data / privacy & data ethics (#1080):** clean.
- **Destructive or bulky data changes:** clean.

## Findings
### 🔴 Blocking (resolved in follow-up commit)
1. Validated existing stored centroid dimensions and newly computed curated centroid dimensions **before** upserting into `bronze.bronze_question_centroid` in `assign_instances.run()`, raising `IncompatibleEmbeddingError` without persisting mixed-dimension vectors.

### 🟡 Should fix (resolved in follow-up commit)
2. Guarded `compute_curated_centroid_rows()` against non-finite (`NaN`/`Inf`) exemplar vectors (`np.all(np.isfinite(arr))`) and non-finite centroid norms (`math.isfinite(norm)`).
3. Added regression tests for mismatched curated centroid dimensions (verifying zero writes + `IncompatibleEmbeddingError`), zero-norm/`NaN`/`Inf`/missing-dir/duplicate-CSV edge cases, and `cluster_questions.run()` curated-wins collision handling.

### 🔵 Nits (resolved in follow-up commit)
4. Added deterministic `occurred_at desc nulls last` tie-breaker in `stg_question_instance.sql`.
5. Added optional `seeds_dir: Path | None = None` parameter to `cluster_questions.run()`.
6. Logged a warning in `curated.py` when an exemplar's embedding dimension disagrees with other exemplars for the same question.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Pass | Branch `fix/2007-curated-question-centroids`, `Closes #2007`, issue #2007 has all 4 sections |
| Conventional Commits | Pass | Conventional Commit messages with Co-authored-by trailer |
| No fabricated data | Pass | Scan clean |
| Naming | Pass | Matches issue #2007 Contract; hash parity verified against `policy_question.sql` |
| Docs | Pass | Updated `web_docs/docs/development/batch-load-tab.md` |
| Tests | Pass | 18 pytest tests (including Postgres `REQUIRE_DB_TESTS=1`), `ruff`, and `dbt compile` all clean |

## Verdict
**`approve`** — Ready to merge once required CI checks finish green on the latest commit.
