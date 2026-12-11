---
pr: 3213
branch: feat/3203-side-vote-score
title: "feat(llm): free side-or-vote scorer picks meetings before the paid read"
author: jcbowyer
reviewed_at: 2026-12-11
reviewer: python-packages-specialist subagent (read-only) and coordinator
verdict: approve
---

# PR Review: feat(llm): free side-or-vote scorer picks meetings before the paid read

## Summary
The PR adds `python -m llm.claude.side_vote_score`. It scores each (meeting, Tier 1 topic) for free: it counts
public-speaking, vote and stance markers near the topic's phrases in transcripts read DB-first and read-only, and
fits a logistic weight per signal plus a base per topic. It reports cross-validated precision and recall at a cut
chosen without the test fold, and scores the saved Haiku screen rows against the same labels. It also forecasts
Alabama's unread 2023-2025 meetings. `audio_extract batch --ranked` reads the scorer's list, highest first.

The reviewer found no critical issues. Two important robustness findings were verified and fixed in the follow-up
commit. Verdict: approve.

## Scope of Change
- Files changed: 6 (about +1,900 / -6), counting this review file
- Areas touched: packages (llm), web_docs
- Commits:
  - 11b539967 feat(llm): free side-or-vote scorer picks meetings before the paid read (#3203)
  - the follow-up fix commit with this review
- Range reviewed: `origin/main...feat/3203-side-vote-score`

## CI Status
| Check | Status |
|---|---|
| Frontend Build | pass (first commit) |
| Documentation Build | pass (first commit) |
| Backend Tests | pending at review time; rerun on the fix commit |
| API Types | pending at review time; rerun on the fix commit |
| PR conventions | pass |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** clean. The tests use only the env-var name `GEMINI_API_KEY_1` as a default argument, never a value.
  The DSN was passed on the command line locally and isn't in the diff.
- **Fabricated data in a served path:** clean. Nothing in `api/` or `web_app/` changed. The `WEIGHTS` constants are
  the fitted model, not displayed figures. Every number in the docs and PR comes from the calibration and forecast
  JSON written by the CLI.
- **Personal data:** clean. Transcripts are read in memory only. Outputs hold ids, counts and scores. The docs and PR
  contain no names or quotes.
- **Destructive data changes:** clean. Warehouse access is read-only, and there is no bronze table and no
  `data/cache` deletion. Outputs are new files under `data/cache/side_vote_score/`, which isn't committed.

## Strengths
- Calibration hygiene:
  - Outer 5-fold split by meeting hash, with an inner cross-validation for the cut.
  - The shipped cut comes from held-out scores.
  - Labelled pairs the scorer can't see count as misses.
- The yes/no vote definition (passed or failed) is reported beside the looser one, as the owner asked.
- It is numpy-only, so CI needs no scikit-learn. The numpy fit matches sklearn's weights to the third decimal.
- The scorer is interpretable: five signal weights and seven topic bases, listed in the docs.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
1. **Fixed.** `side_vote_score.py`, `rank_meetings`: a row without `predicted` dropped its meeting.
   - Verified by reading the code: only `== "read"` was kept.
   - Now only an explicit `skip` drops a meeting. Test: `test_rank_meetings_reads_a_row_without_a_decision`.
2. **Fixed.** `side_vote_score.py`, `fit`: a one-class fold raised and aborted calibration.
   - Now it falls back to a smoothed base rate with zero signal weights, and logs a warning.
   - Test: `test_fit_with_one_label_falls_back_to_the_base_rate`.

### 🔵 Nits / suggestions (Minor)
1. **Checked.** The 158/113 counts could be inflated by meetings with no text or no candidate.
   - The report now has `without_candidates`. It is 0, and all 271 meetings have text. The docs say so.
2. **Documented.** The shipped weights are fitted on all 271, while the cut comes from held-out scores.
   - The docs caveat this: the read share on new meetings may land slightly off 90%.
3. **Documented.** With `--gate --ranked`, the scorer's order replaces the gate's. The help text and docs now say so.
4. **Left as is.** `_logistic` is Newton's method without damping.
   - The L2 penalty, the jitter and the `log1p` features keep it stable.
   - The test `test_fit_recovers_the_direction_of_a_signal` covers separable synthetic data.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | `feat/3203-side-vote-score`, `Closes #3203`; issue has the four parts; follow-up #3212 filed |
| Conventional Commits | Yes | co-author trailer present |
| No fabricated data | Yes | scan clean |
| New Python in `packages/` | Yes | `packages/llm/src/llm/claude/side_vote_score.py`, argparse `main()` |
| dbt for transformations | Yes | no warehouse transformation; the module only scores text (ML) and reads tables |
| Naming | n/a | no models or tables |
| Keys | n/a | no table written (JSON lines only) |
| Calendar years | Yes | `year` serialized as a string in the JSON lines |
| Scope label / match evidence | n/a | no UI |
| Docs | Yes | `web_docs/docs/development/side-vote-scorer.md`, kebab-case, frontmatter |
| Telemetry and logging | Yes | loguru |
| Tests | Yes | 18 scorer tests and 2 batch tests on synthetic captions, no DB |
| Shared libraries | Yes | `packages/llm/src/llm/claude` and `llm/gemini/tests` ran (405 passed before the fix, then the touched files again) |

## Test Coverage
- Covered:
  - markers counted only inside the window, and phrases split across cues;
  - window merging, score ordering and `choose_cut`;
  - precision and recall, and cross-validation completeness and separation;
  - the one-class fallback, ranked ordering, forecast attribution and the Haiku screen report;
  - `batch --ranked` ordering through `run_batch` and the CLI flag.
- Not covered by unit tests: the SQL loaders. They were exercised read-only against the local warehouse (271
  calibration meetings, 983 forecast meetings).
- Run locally:
  - `pytest packages/llm/src/llm/claude packages/llm/src/llm/gemini/tests`: 405 passed, then 52 passed on the touched
    test files after the fix.
  - `ruff check`: clean.

## Verdict
Approve. Nothing is blocking, and both important findings are fixed with tests. Merge once the required CI is green
on the fix commit.
