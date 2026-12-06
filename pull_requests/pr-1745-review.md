---
pr: 1745
issue: 773
branch: fix/773-stop-analysis-on-gemini-402
title: "fix(batch-jobs): the analyze stage stops at the first Gemini 402"
author: jcbowyer
reviewed_at: 2026-12-04
reviewer: coordinator (Claude Fable 5.2, nightly self-patch run); the author of the change, so not an independent read
verdict: approve-with-nits
---

# PR Review: fix(batch-jobs): the analyze stage stops at the first Gemini 402

## Summary

When the prepaid Gemini credits are gone, the analysis now exits 4 with one line, and the crawl script stops its
analyze stage at the first such exit instead of starting the analysis for every jurisdiction and calling each one
"skipped". The Python and shell halves each have tests that failed before the change, and the shell tests run the
script's own `analyze_one` and `run_analyze` text. Nothing blocks. What is not proven: no real 402 was seen, and the
whole script was not run. The should-fix items are small leftovers of the design, not defects in what #773 asks for.

## Scope of Change

- Files changed: 7 (+282 / -9), plus this review file
- Areas touched: api, packages (llm, scrapers), web_docs
- Commits: 451cc56 fix(batch-jobs): the analyze stage stops at the first Gemini 402
- Range reviewed: merge base with `main` (9ce0f3f)..451cc56

## CI Status

| Check | Status on 451cc56 |
|---|---|
| Frontend Build (TypeScript + Vite) | pass |
| Documentation Build (Docusaurus) | pass |
| Backend Tests (Python) | running when this was written |
| API Types (OpenAPI -> TypeScript) | running when this was written |
| PR conventions (linked issue) | pass |

Local, on 451cc56: `REQUIRE_DB_TESTS=1 python -m pytest -q -p no:cacheprovider` 3948 passed, 82 skipped (main: 3934
passed, 82 skipped), which covers `packages/llm/tests`, `packages/scrapers/tests` and the root `tests/` that import
them. `bash -n` on the script clean. `ruff check` on the two new test files clean. The shell tests were run three
times in a row.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: clean. The probe test passes the literal `not-a-real-key` to a stand-in client; no key is read or printed.
- Fabricated data in a served path: clean. No figure is added. The jurisdiction ids in the tests are the ones quoted
  in the issue and stay in `tests/`.
- Personal data, privacy and data ethics: clean.
- Destructive or bulky data changes: one `rm -f` of the run's own stop file (a zero-byte marker this script writes).
  It touches nothing under `data/cache/`.

## Strengths

- `GeminiBillingExhausted` subclasses `SystemExit`, so the key-rotation loop in `ensure_valid_gemini_api_key`, which
  catches `SystemExit` and reads the message, behaves as before, and so does every other caller.
- Exit code and message are constants next to the exception, and `main` is the only place that turns one into the
  other.
- The stop is a file, so `PARALLEL` workers (subshells) share it, and `set -o noclobber` makes exactly one worker
  print the STOP line.
- The tests cut the two functions out of the real script, so they cannot drift from it, and run under
  `set -euo pipefail` as the script does.
- The PR found that the dashboard's billing pattern did not match the STOP line, which the issue assumed it did, and
  added the pattern with a test.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

1. **A real 402 was not seen.** The probe test raises an error carrying the 402 text quoted in #773 and relies on the
   existing `is_genai_billing_error` to sort it. If Google's wording differs from what that function matches, the run
   exits 1 as before and the loop does not stop. Checking needs a depleted key, which this run does not have.
2. **Each stage tries once.** In `all`, `run_reports_light` follows `run_analyze_light`; each call removes the stop file
   and starts one jurisdiction before stopping again. That is one wasted start per stage, by design (a stage on another
   model must not be blocked by Gemini's billing), but with a Gemini model on both stages the log shows two STOP lines.
3. **The stop file is left behind.** Without `RUN_DIR` it is `${TMPDIR:-/tmp}/analyze_billing_stop.<pid>` and nothing
   removes it when the run ends. Zero bytes each, and a later run with a recycled PID removes it before starting, but
   they collect. A `trap` on exit would clear it.

### 🔵 Nits / suggestions (Minor)

1. With `PARALLEL` > 1, workers already running when the stop is written also exit 4 and print nothing, and a worker
   that finishes later can print after the STOP line, so the log does not always end with it. Sequential runs do.
2. Exit 4 covers the key check only. A 402 in the middle of a jurisdiction still goes through that run's own error
   handling and reaches the shell as before.
3. `main` uses `print(..., file=sys.stderr)` where the repo rule prefers `loguru`. Kept on purpose: #773 asks for one
   exact line, and a loguru line would carry a timestamp and level in front of it.
4. The issue names `is_billing_exhaustion`; the function is `is_genai_billing_error`. Said in the PR body.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Branch `fix/773-stop-analysis-on-gemini-402`; `Closes #773`; the issue has the four parts |
| Conventional Commits | Yes | `fix(batch-jobs): ...` with the co-author trailer |
| No fabricated data | Yes | Scan clean |
| New Python in `packages/` | Yes | Library change in `packages/llm`; nothing new under top-level `scripts/` (the shell script already lives in `packages/scrapers/scripts/`) |
| dbt for transformations | n/a | No SQL |
| Docs | Yes | `development/batch-analysis-light-full-design.md`, a dated section |
| Telemetry and logging | Mostly | See nit 3 |
| Tests | Yes | Exit code, message, the loop stopping after the first 4, parallel, exit 1 and other codes |
| Shared libraries | Yes | `packages/llm` tests and their dependents ran in the full suite |

## Test Coverage

Covered: the constants; the pool check and the single-key probe raising the new exception; `main` exiting 4 with one
line and leaving other exits alone; the loop stopping after the first 4, in the middle of a list and with two
workers; a stale stop file; exit 1, 2 and 5 keeping their warnings; the stop file's name without `RUN_DIR`; the
banner pattern. Not covered: a real Gemini 402, the whole script from its entry point, and `each` mode beyond a check
of its text.

## Verdict

approve-with-nits. Nothing must change first. The owner merges.
