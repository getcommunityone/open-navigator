---
pr: 3061
branch: fix/3021-part2-only-dry-run
title: "fix(llm): meeting_transcript_policy --part-2-only honours --dry-run"
author: jcbowyer
reviewed_at: 2026-12-10
reviewer: coordinator (independent reviewer agent; no subagent spawned)
verdict: approve-with-nits
---

# PR Review: fix(llm): meeting_transcript_policy --part-2-only honours --dry-run

## Summary
Before this change, `--part-2-only --dry-run` ignored `--dry-run`: `run_part2_only_batch` never read it, and
`run_pipeline` still ran the Gemini key check (itself a paid call) for that mode. A run meant to check scope could bill
the Part 2 model and write reports. The PR adds a dry-run branch to `run_part2_only_batch`. The branch sits after the
same file selection a real run uses (tier filter, `--video-id`, latest-only dedupe, `--days`, skip of existing reports,
`--limit`). It prints each analysis with its video id and report path, then returns. The PR also skips the key check
for every dry run. I checked that the new tests fail on `main`'s source and pass with the change. Both Done-when lines
are met, and the scans are clean. Approve, with one optional nit.

## Scope of Change
- Files changed: 3 (+123 / -8)
- Areas touched: packages (llm), web_docs
- Commits: 40e41fc2f fix(llm): meeting_transcript_policy --part-2-only honours --dry-run
- Range reviewed: `4998551d0..40e41fc2f` (merge base with `origin/main` to PR head)

## CI Status
Read on head `40e41fc2f` while writing this review.

| Check | Status |
|---|---|
| Frontend Build (TypeScript + Vite) | pending |
| Documentation Build (Docusaurus) | pending |
| Backend Tests (Python) | pending |
| API Types (OpenAPI -> TypeScript) | pending |
| CodeQL: Analyze (python) | pending |
| CodeQL: Analyze (javascript-typescript), Analyze (actions) | pass |
| Docker Build Test | skipped (no Docker files changed; not required) |

The required checks hadn't finished yet. Wait for them to go green before merging.

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** clean. No keys, tokens, credentialed URLs or `.env` content. The test uses a fake jurisdiction id and
  fake video ids (`AAAAAAAAAAA`, `BBBBBBBBBBB`).
- **Fabricated data in a served path:** clean. Nothing changes in `api/` or `web_app/src/`.
- **Personal data / privacy and data ethics:** clean. Nothing is stored, logged or served about people, and nothing
  is scraped. The dry run prints only video ids and local file paths.
- **Destructive or bulky data changes:** clean. Nothing is deleted, there are no warehouse writes, and no large
  files are added. The test writes only under `tmp_path`.

## Strengths
- The dry-run return comes after every selection step, so the dry run lists exactly what a real run would bill for,
  including the #1634 skip of reports already written and the `--limit` that counts only remaining work.
- The `needs_api` expression is simpler now (`not args.transcript_only and not args.dry_run`). It doesn't change the
  other modes, which already skipped the key check on a dry run.
- The test stubs every way a dry run could cost money or write a file (`ensure_valid_gemini_api_key`,
  `call_gemini_text`, `generate_part2_markdown`, `write_part2_report`, `run_part2_for_analysis_file`) so that each one
  raises if it is called. It also snapshots the jurisdiction folder to show that no file is written.
- The output style (`print`, numbered rows) matches the existing `--from-bronze` and `--video-id` dry runs (#2688).
- The docs change ships in the same PR, and it removes the stale "does not honour `--dry-run` yet" line.
- The PR body says plainly that `--days` still reads the database in a dry run. That read is read-only.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
None.

### 🔵 Nits / suggestions (Minor)
- `packages/llm/src/llm/gemini/meeting_transcript_policy.py:1013` (the dry-run header line): the header names the
  tier but not the Part 2 model that a real run would bill. The `--video-id` dry run prints `model=...`, and a cost
  check is the main reason to run a dry run. Checked: a real run picks the model at line 818 as
  `(args.part_2_model or args.model or default_flash_lite_model()).strip()`. Fix (optional): add that value to the
  header, for example `... (tier={tier}, model={model}) would report on N analysis file(s)`.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Pass | Branch `fix/3021-part2-only-dry-run`; body says `Closes #3021`; #3021 has Problem, Done when, Contract, Read first |
| Conventional Commits | Pass | `fix(llm): ...` with the co-author trailer |
| No fabricated data | Pass | Scan clean |
| New Python in `packages/` | Pass | Changes are in `packages/llm` only; nothing in `scripts/` |
| dbt for transformations | N/A | No SQL logic |
| Naming | N/A | No models or columns |
| Keys | N/A | No `public` models |
| Calendar years | N/A | |
| Scope label matches filter | N/A | No UI |
| Match evidence on filtered tiles | N/A | No UI |
| Docs | Pass | `web_docs/docs/development/transcript-analysis-cost.md` updated, as Done-when asks |
| Telemetry and logging | Pass | Logging stays on loguru; the dry-run listing goes to stdout, like the #2688 dry runs |
| Tests | Pass | A new regression test fails on `main` and passes with the change (checked locally) |
| Shared libraries | Pass | Ran the `llm` test files that use `meeting_transcript_policy`; no other package calls `run_part2_only_batch` |

## Test Coverage
Run locally in `/home/developer/projects/on-3021`, using the repo `.venv` with `PYTHONPATH=packages/llm/src` (I
confirmed the module loads from the worktree):
- `pytest packages/llm/tests/test_part2_only_dry_run_3021.py`: 2 passed.
- With `main`'s `meeting_transcript_policy.py` swapped in (then restored): both new tests fail with
  `AssertionError: no model call, key check or report write may run in a dry run`. That proves they catch the
  regression.
- Every `packages/llm/tests/*.py` file that mentions `meeting_transcript_policy`, including
  `test_transcript_policy_dry_run_2688.py` and `test_part2_skip_existing_reports_1634.py`: 238 passed.
- `ruff check` on the changed source and test file: all checks passed.
- No test needed a live database. None was used, and no network or model calls were made.

Not covered by a test: `--video-id` and `--days` together with `--part-2-only --dry-run`. The docs say both apply.
That holds in the code, because both filters run before the dry-run branch, in code that a dry run and a real run
share. `--days` needs a database, so an offline test would have to stub `fetch_video_ids_within_days`. This is a
possible follow-up, not a gap that blocks this PR.

## Verdict
**approve-with-nits.** The change does what #3021 asks, and the test proves it. Nothing blocks it. The model-name nit
is optional. Merge once the required CI checks (Frontend Build, Documentation Build, Backend Tests, API Types) are
green on `40e41fc2f`.
