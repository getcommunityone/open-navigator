---
pr: 5621
branch: feat/5606-llm-eval-suite-and-ci
title: "feat(llm): unified eval suite, reviewed-meeting golden seeds, text rubric & prompt-change CI"
author: jcbowyer
reviewed_at: 2026-12-29
reviewer: subagent (research rubric reviewer) and coordinator
head_sha: d00b49c17fad9ebbdd92fe10fc577d214c542318
verdict: approve
---

# PR Review: feat(llm): unified eval suite, reviewed-meeting golden seeds, text rubric & prompt-change CI

## Summary

Adds five missing AI evaluation capabilities in `packages/llm/src/llm/eval/` and `.github/workflows/llm-evals.yml` for issue #5606 (Refs #446): (1) promotes real, human-verified meetings from `dbt_project/seeds/reviewed_meeting_summary.csv` into `packages/llm/src/llm/eval/golden/` (`by5NEmo1bSI.json`, `bTfTdKF2lUQ.json`); (2) closes the production-feedback loop with `llm.eval.promote_reviewed --write/--check`; (3) adds a free-text neutrality (#4493), content-safety (#4997), privacy, factual-contradiction (#5465), and judge-calibration rubric (`llm.eval.text_rubric`); (4) unifies all six eval layers plus SHA-256 prompt inventory into `python -m llm.eval.suite`; and (5) wires a prompt-change CI gate (`.github/workflows/llm-evals.yml`) with an opt-in capped `workflow_dispatch` live-model smoke check.

An initial read-only subagent review returned `request-changes` after catching a blocking tuple-unpack bug in `suite.check_side_reasons(tags_paths=...)` plus seven should-fix items (missing `Co-Authored-By:` trailer, substring `"tif"` false positives, past-tense `"overrode"` / multi-clause veto detection, missing-released topic guard, `hate_speech` safety coverage aligned with `api/content_safety.py`, `loguru` logging, and `corrected_summary` drift detection). All blocking, should-fix, and nit findings were fixed and re-verified on `d00b49c`. Verdict: **approve**.

## Scope of Change

- Files changed: 10 (`+1863 / -3`, excluding generated files)
- Areas touched: `packages/llm`, `.github/workflows`, `web_docs`
- Commits:
  - `d00b49c` `feat(llm): unified eval suite, reviewed-meeting golden seeds, text rubric & prompt-change CI (#5606)`
- Range reviewed: `04b192776e7f1d417e5812e6190106989e1957a4..d00b49c17fad9ebbdd92fe10fc577d214c542318`

## CI Status

| Check | Status |
| --- | --- |
| `ruff check` (changed Python files) | PASS (0 errors) |
| `pytest` (eval, gold-set & convention suites) | PASS (135 passed in 3.83s) |
| `python -m llm.eval.suite --gate --markdown` | PASS (6/6 suites, 13 prompts tracked) |
| `.github/workflows/llm-evals.yml` YAML parse | PASS |
| GitHub Actions CI (`ci-build-test`, `llm-evals`, `pr-conventions`) | Pending push / PR creation |

## Scans (secrets, fabricated data, personal data, destructive data changes)

- **Secrets:** Clean. No API keys, tokens, passwords, `.env` content, or cookies committed. `.github/workflows/llm-evals.yml` passes `${{ secrets.GEMINI_API_KEY }}` only via `env:`.
- **Fabricated data in served paths:** Clean. No `api/` or `web_app/src/` serving code touched. Both golden files (`by5NEmo1bSI.json`, `bTfTdKF2lUQ.json`) come from real human-verified records in `dbt_project/seeds/reviewed_meeting_summary.csv` (#5465). Synthetic sentinel strings live only inside offline eval checks.
- **Personal data & Privacy/data ethics (`AGENTS.md` #1080):** Clean. Only named individual in golden files is `Councilwoman Collins` (public official acting in her official capacity). No resident enrichment, sensitive traits, minors, or PII stored or logged.
- **Nonprofit and neutral (`AGENTS.md` #4310, #4493, #4570):** Clean. No partisan, candidate, ballot-measure, religious, or loaded language in CommunityOne's voice; `text_rubric.py` enforces #4493 outside quoted speech.
- **Content safety (`AGENTS.md` #4997):** Clean. Does not surface third-party content or weaken any filter; `text_rubric.py` enforces explicit sexual, self-harm, hate-speech, spam/scam, and gore checks aligned with `api/content_safety.py` (#5252, #5492), covered by parameterized tests and 5 negative sentinels.
- **Destructive or bulky data changes:** Clean. No deletions of `data/cache/`, no bulky dumps, no warehouse DDL outside dbt.

## Strengths

- Reuses existing repo modules cleanly (`llm.prompt_version`, `llm.eval.score_golden`, `llm.typesafe.speaker_stance_gold`, `llm.typesafe.screen_news_headlines`, `llm.claude.side_reasons_agreement`) with zero DB or network dependency in offline CI.
- Closes the loop from `dbt_project/seeds/reviewed_meeting_summary.csv` directly into `packages/llm/src/llm/eval/golden/` with MD5 and `corrected_summary` drift detection.
- Respects `AGENTS.md` paid-compute rules: PR CI runs strictly offline/free, and live-model smoke eval is opt-in via `workflow_dispatch` with a hard cap of 3 golden meetings.

## Findings

### 🔴 Blocking (Critical)

None remaining. (Initial review finding in `suite.py:check_side_reasons(tags_paths=...)` — unpacking the `(Score, dict[str, Score])` tuple from `side_reasons_agreement.score()` — was fixed on `d00b49c` and covered by `test_unified_suite_scores_side_reasons_tags_without_crashing`.)

### 🟡 Should fix (Important, non-blocking)

None remaining. (All 7 initial review items — `Co-Authored-By:` trailer, whole-word `TIF` matching, past-tense `overrode` & clause-scoped veto detection, missing-released topic check in `check_speaker_stance_gold`, `hate_speech` coverage in `text_rubric.py`, `loguru` logging across all 3 CLIs, and `corrected_summary` drift check in `promote_reviewed.py` — were fixed and verified on `d00b49c`.)

### 🔵 Nits / suggestions (Minor)

- When the PR is opened on GitHub, ensure `pull_requests/pr-<n>-review.md` matches the assigned PR number (either via the `pr-conventions` auto-review job or by renaming this file).
- Issue #5606 can be linked to its Jira `SCRUM` story in the PR Attributes table once assigned.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
| --- | --- | --- |
| Issue first | ✅ Pass | Issue #5606 opened with `Problem`, `Done when`, `Contract`, `Read first`; branch `feat/5606-llm-eval-suite-and-ci` matches `<type>/<issue>-<slug>`. |
| Conventional Commits + co-author trailer | ✅ Pass | `feat(llm): ... (#5606)` with `Co-Authored-By:` trailer. |
| No fabricated data | ✅ Pass | Only real human-verified meetings from `reviewed_meeting_summary.csv` in `eval/golden/`. |
| New Python in `packages/` | ✅ Pass | All new CLIs live under `packages/llm/src/llm/eval/` (`python -m llm.eval.*`); nothing added in `scripts/`. |
| dbt for transformations | ✅ Pass | N/A — no warehouse SQL transformations touched. |
| Naming / Keys / Calendar years / UX rules | ✅ Pass | N/A — no dbt models, API endpoints, or frontend views touched. |
| Docs | ✅ Pass | `web_docs/docs/development/evals.md` is kebab-case with YAML frontmatter and added to `web_docs/sidebars.ts`; no new root `.md` files. |
| Telemetry and logging (`loguru`) | ✅ Pass | All three new CLI modules log via `loguru.logger`. |
| Tests | ✅ Pass | 135 tests pass (`test_eval_suite_5606.py`, `test_score_golden_446.py`, `test_speaker_stance.py`, `test_screen_news_headlines.py`, `test_side_reasons.py`, `test_pr_conventions.py`, `test_brand_name.py`), covering all new CLI flags and regression paths. |
| Shared libraries | ✅ Pass | `packages/llm` eval & gold-set suites ran and passed; no breaking change to `packages/ingestion` or `api`. |

## Test Coverage

- `ruff check` on `promote_reviewed.py`, `text_rubric.py`, `suite.py`, `test_eval_suite_5606.py`: **All checks passed**.
- `pytest` on `test_score_golden_446.py`, `test_eval_suite_5606.py`, `test_speaker_stance.py`, `test_screen_news_headlines.py`, `test_side_reasons.py`, `test_pr_conventions.py`, `test_brand_name.py`: **135 passed in 3.83s**.
- `python3 -m llm.eval.suite --gate --markdown`: **PASS (6/6 suites, 5/5 negative sentinels caught, 13 prompt versions stamped)**.
- Not run locally: Docusaurus full build (`npm run build` in `web_docs/`) and live-model `workflow_dispatch` smoke job (will run in GitHub Actions once pushed).

## Verdict

**approve** — All mandatory scans are clean, all review findings from the independent pass are fixed and verified, and all 135 local tests plus the unified eval gate pass.
