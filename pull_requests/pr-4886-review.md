---
pr: 4886
branch: feat/3973-free-daily-timer
title: "feat(llm): run the free-key Gemini audio pass from a daily timer"
author: jcbowyer
reviewed_at: 2026-12-20
reviewer: subagent (python-packages-specialist, read-only) and coordinator
verdict: approve-with-nits
---

# PR Review: feat(llm): run the free-key Gemini audio pass from a daily timer

## Summary
The PR adds a systemd user timer that runs `llm.gemini.free_daily` at 00:30 Pacific, after the free Gemini quota
resets, and then loads the new transcripts' turns. `Persistent=true` starts a missed run when the machine is back, so
a reboot no longer ends the reads, as it did at 23:46 CST on 2026-12-17. `free_daily` now leaves out meetings that
already have a finished transcript, so the timer can read the same list every day. The reviewer confirmed that the
skip matches the file `audio_extract.run_transcribe` writes, that `load_pass2 --pass1-unread` calls no model, and that
the systemd settings work as the comments say. Two minor points were fixed on the branch (263416014). One is left as a
nit. Approve with nits.

## Scope of Change
- Files changed: 5 (+108 / -3, excluding this review file)
- Areas touched: packages (llm), web_docs
- Commits:
  - 5b19de5af feat(llm): run the free-key Gemini audio pass from a daily timer
  - 0092a1882 docs(pr-4886): auto-write rubric review [skip review]
  - 263416014 fix(llm): keep free_daily tests off the real cache; load problems don't fail the pass
- Range reviewed: `e72207028..263416014`

## CI Status
| Check | Status |
|---|---|
| PR conventions (linked issue) | pass |
| Trusted author | pass |
| Backend Tests (Python) | pending at review time |
| Documentation Build (Docusaurus) | pending at review time |
| API Types (OpenAPI -> TypeScript) | pending at review time |
| Frontend Build (TypeScript + Vite) | skipped (no frontend change) |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean. The units read `.env` through `EnvironmentFile`; no key is in the diff.
- Fabricated data in a served path: clean. Nothing in `api/` or `web_app/` changes.
- Personal data / privacy: clean. The run logs only key names (existing `free_daily` behaviour).
- Nonprofit and neutral: clean. Nothing served changes.
- Destructive or bulky data changes: clean. Nothing is deleted; the log goes under `data/cache/gemini_free_daily/`.

## Strengths
- The skip keeps half-done meetings, so the slices already saved are reused, not paid for again in quota.
- `ExecStopPost` loads the turns even when the pass ends badly, so a day's finished transcripts always reach the count.
- The log is under `data/cache`, so the existing job alerts (#4344) watch the run without new setup.
- Merging changes nothing on the machine; installing is a documented, reversible step.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
None.

### 🔵 Nits / suggestions (Minor)
- `packages/llm/systemd/gemini-free-daily.service`, `StandardOutput=append:`. systemd doesn't create the log's folder,
  and `data/cache/gemini_free_daily` doesn't exist yet (checked). Without it the unit fails with status 209/STDOUT.
  The install step in the docs runs `mkdir -p` first, which covers it. An `ExecStartPre` mkdir wouldn't help, because
  the output file is opened before it runs. Left as is.
- Fixed in 263416014: the existing `main()` tests read the real `data/cache/gemini_audio` through `drop_transcribed`
  (verified at `test_free_daily_3973.py:89`, `meeting_source` fake with `audio_root=None`). An autouse fixture now sets
  `OPEN_NAVIGATOR_ROOT` to a temporary folder.
- Fixed in 263416014: `load_pass2` returns 1 when any transcript has a problem (`load_pass2.py`, last line of
  `main`), which would have marked the day's Gemini pass failed. `ExecStopPost=-` now ignores that exit code; the
  problems still go to `free_daily.log`.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Branch `feat/3973-free-daily-timer`; `Refs #3973` (the issue stays open for the meeting-list refresh); issue has all four parts |
| Conventional Commits | Yes | Both commits, with co-author trailer |
| No fabricated data | Yes | Scan clean |
| New Python in `packages/` | Yes | Change is in `packages/llm`; units sit in `packages/llm/systemd/`, like other packages' units |
| dbt for transformations | n/a | No SQL logic |
| Naming / Keys / Calendar years | n/a | No models |
| Docs | Yes | `web_docs/docs/development/batch-jobs-stage-counts.md` updated in the same PR |
| Telemetry and logging | Yes | `loguru` |
| Tests | Yes | `test_drop_transcribed_keeps_unread_and_half_done` fails without `drop_transcribed` |
| Shared libraries | Yes | `llm` tests and the dependent `test_audio_extract_failures_3412.py` run |

## Test Coverage
New test for the skip (finished transcript left out; half-done and unread kept). Run locally: the `free_daily`,
`load_pass1_unread` and `llm/gemini/tests` suites (505 passed), `test_audio_extract_failures_3412.py` (22 passed), and
after the fix `test_free_daily_3973.py` (22 passed). `ruff check` and `ruff format --check` are clean, and
`systemd-analyze --user verify` passes on both units. The timer itself isn't exercised by a test; it is checked by
installing it. The docs build is left to CI (the local docs site stays off, #4382).

## Verdict
approve-with-nits. Nothing blocks. Merge when Backend Tests, Documentation Build and API Types are green.
