---
pr: 3704
branch: fix/3146-batch-pass1-release
title: "fix(llm): batch Pass 1 holds output overruns, adds release and a provisional manifest"
author: claude (cloud worker 5)
reviewed_at: 2026-12-15
reviewer: python-packages-specialist subagent (read-only) and coordinator
verdict: approve-with-nits
---

# PR Review: fix(llm): batch Pass 1 holds output overruns, adds release and a provisional manifest

## Summary
This PR closes the three edge paths in `llm.gemini.audio_batch` that PR #3141's round-4 review left open.
- A slice billed past its `max_output_tokens` is now `blocked_output_overrun`. It keeps `submit` refused until `release` clears it; raising `VIDEO_TOKENS_PER_SECOND` no longer clears it.
- A `release` command settles kept reservations and logs each one in `release_log`.
- `run_submit` now writes a provisional manifest before `create_job`.

The reviewer found one Important defect. Releasing an overrun dropped the token-rate block for a slice that had also read more input than reserved. It is fixed in 7075fd3, with a regression test. All Done-when items are met with fake-only tests. No paid call is made.

## Scope of Change
- Files changed: 5 (about +370 / -25)
- Areas touched: packages (llm), web_docs, pull_requests
- Commits:
  - 0a811cb fix(llm): batch Pass 1 holds output overruns, adds release and a provisional manifest
  - 7075fd3 fix(llm): release keeps the token-rate block and writes its log before settling
- Range reviewed: `4746087..7075fd3`

## CI Status
| Check | Status |
|---|---|
| Required checks | read on the head commit before merge |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data: clean. No served path is touched.
- Personal data: clean.
- Destructive data changes: clean. `release` settles reservations only on the operator's command, and only for a job that is collected or ended, or that lost its name.

## Strengths
- The issue's own probe is a test: 32,768 output tokens plus 20,000 thinking tokens, then the rate constant raised by 1 still blocks submit.
- The provisional manifest closes the crash window without loosening the cap. A 4xx still releases the reservations and deletes the manifest.
- The release log is written before any reservation is settled, so a crash keeps the reservations counted.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
- Fixed in 7075fd3: `audio_batch.py` `over_worst_case_requirements`. After `release`, an overrun's outcome `released_output_overrun` was no longer counted for the rate block, even when its observed input rate passed the rate it was sent at. It now is (`_was_overrun`). Covered by `test_releasing_an_overrun_keeps_the_rate_block_when_input_was_over_too`.
### 🔵 Nits / suggestions (Minor)
- `run_release` has no hard guard that a dry run came first. It prints the listing on every run, and for a manifest with no job name it warns to check the console first. A `--yes` flag could be added if operators find this too loose.
- The overrun test uses `>` max_out, while the "wrote the output cap" warning uses `>=`. This is intentional: only billing *past* the cap breaks the worst case.
- Interactive `transcribe` has the same overrun gap, noted in the issue. It is out of this issue's Done-when.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Branch `fix/3146-…`, body `Closes #3146` |
| Conventional Commits | Yes | Both commits, co-author trailer |
| No fabricated data | Yes | |
| New Python in `packages/` | Yes | New CLI subcommand on `python -m llm.gemini.audio_extract` |
| dbt for transformations | N/A | |
| Docs | Yes | Plan section 4c names the release command |
| Telemetry and logging | Yes | loguru |
| Tests | Yes | 9 new tests; each fails without the change |
| Shared libraries | Yes | `packages/llm/src/llm/gemini/tests/`: 440 passed; 2 fail locally only because `anthropic` isn't installed in the review venv (CI installs it) |

## Test Coverage
- Run locally: `pytest packages/llm/src/llm/gemini/tests/test_audio_batch.py` (33 passed) and the whole gemini tests folder.
- `ruff check` is clean on the changed files.
- Not covered: the real Batch API. That is by design, since #3098's verification run waits on the owner.

## Verdict
approve-with-nits. Merge once the required CI checks are green.
