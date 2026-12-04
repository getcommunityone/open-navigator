---
pr: 1755
branch: feat/1682-gdelt-resume-nightly
title: "feat(ingestion): the GDELT loader resumes from its file log and runs nightly"
author: jcbowyer
reviewed_at: 2026-12-04
reviewer: python-packages-specialist subagent (read-only) and coordinator (Claude Code)
head_sha: 88fc2e3c
verdict: approve-with-nits
---

# PR Review: feat(ingestion): the GDELT loader resumes from its file log and runs nightly

## Summary

The GDELT bulk loader gets `--resume` (read every file not landed yet), a one-hour lag behind the newest listed
file, an https base URL, and a step in the nightly crawl. A read-only subagent reviewed the first commit and found
four defects and several test gaps. The most serious: a file with broken compressed data raised an error nothing
caught, and because a resume run reads oldest first, that file would have stopped every later run at the same
place. The second commit fixes all four with tests. Verdict: approve-with-nits.

## Scope of Change

- Files changed: 6, plus this review file
- Areas touched: packages (ingestion), `.claude/commands`, web_docs
- Commits:
  - `52f2cb39` feat(ingestion): the GDELT loader resumes from its file log and runs nightly
  - `98ba8250` docs(pr-1755): auto-write rubric review [skip review] (replaced by this file)
  - `88fc2e3c` fix(ingestion): an unreadable GDELT file never stops a resume run
- Range reviewed: `9ce0f3fa..88fc2e3c` (the subagent read `52f2cb39`; the coordinator read `88fc2e3c`)

## CI Status

Read on `98ba8250`. The checks run again on the commit that adds this file, and the merge waits for them.

| Check | Status |
|---|---|
| Documentation Build (Docusaurus) | pass |
| Frontend Build (TypeScript + Vite) | pass |
| Backend Tests (Python) | pending when read |
| API Types (OpenAPI -> TypeScript) | pending when read |
| PR conventions (linked issue) | pass |

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: clean. The repo's secret and private-key hooks passed on both commits.
- Fabricated data in a served path: clean. No served path changes. The counts in the PR body come from real runs.
- Personal data: clean. The loader still reads no person names, quotations or tone scores.
- Privacy and data ethics: clean. The lag means the loader no longer asks for files that are not there yet. A 403
  or 429 still stops the run without a retry, in resume mode too (tested).
- Destructive or bulky data changes: clean. No table changes; bronze grows by about 300 stories a night.

## Strengths

- Resume reads from the file log the loader already keeps, so no new table or state file.
- The look-back means a file left out of the log is asked for again without a separate list of failures.
- A catch-up after a long gap is bounded per run and says what it left.
- The nightly step is written so that no outcome of it stops the meeting crawl.

## Findings

Line numbers are at `52f2cb39`.

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

1. **`gdelt_gkg.py:308-314, 435`: broken compressed data stopped the run, and would have stopped every later one.**
   `read_zip_text` can raise `zlib.error` (also `EOFError`, `NotImplementedError`), and `run()` caught only
   `BadZipFile` and `ValueError`. A resume run reads oldest first, so the next night starts at the same file. Fixed:
   `UNREADABLE` names all five and `run()` skips the file without logging it
   (`test_a_file_with_broken_compressed_data_is_skipped_and_the_run_goes_on`; a second test proves the test zip
   really raises `zlib.error`).
2. **`gdelt_gkg.py:299`: the look-back was 95 files, one short of the day the docs promise.** Fixed: it starts 96
   files before the newest landed one. With an empty log it is still the newest 96 files.
3. **`gdelt_gkg.py:408`: a negative `--max-files` lifted the cap.** Fixed: it is a usage error; 0 still means no limit.
4. **`gdelt_gkg.py:497`: an error page in place of `lastupdate.txt` ended in a traceback.** Fixed: it ends the run
   with one error line and exit code 2, like any other GDELT failure.

### 🔵 Nits / suggestions (Minor)

5. **Exit code 2 also means a usage error** (argparse). The nightly step runs a fixed command, so this only
   happens if that file is edited wrongly. The step now tells the two apart by the error line.
6. **`store.processed_files` had no test.** Added two with a stand-in cursor (missing table, landed names). The SQL
   itself was run on the real warehouse through a read-only connection.
7. **Test gaps filled:** exit code 2 and a closed connection when GDELT refuses a file during a resume; `--last`
   with `--max-files` keeps the newest; the log being ahead of the newest file while an older file is unread.

Left as they are, on purpose:

- `--resume --dry-run` opens the database to read the file log, and a database that cannot be reached ends in a
  traceback. A dry run of a resume has to read the log, and a warehouse failure should be loud. The nightly
  preflight already checks the warehouse answers.
- A real `--resume` run calls `create_tables` and `processed_files` twice (once in `main`, once in `run`). Both
  are cheap and the result is the same.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Branch `feat/1682-gdelt-resume-nightly`; `Closes #1682`; four parts present; contract changes in a dated note |
| Conventional Commits | Yes | Every commit; agent commits carry the co-author trailer |
| No fabricated data | Yes | |
| New Python in `packages/` | Yes | The entry point stays `python -m ingestion.news.gdelt_gkg` |
| dbt for transformations | n/a | No transformation here |
| Naming | n/a | |
| Keys | n/a | No table change |
| Calendar years | n/a | |
| Scope label matches filter | n/a | |
| Match evidence on filtered tiles | n/a | |
| Docs | Yes | The design page and `nightly-crawl.md` describe the nightly resume, the lag and the cap |
| Telemetry and logging | Yes | `loguru`; a warning when files are left unread |
| Tests | Yes | Each behaviour and each fix has a test that failed first, or was checked by breaking the code |
| Shared libraries | Yes | `pytest packages/ingestion/tests`: 1,032 passed |

## Test Coverage

Tested: which files a resume reads (empty log, after the newest landed, an unread file inside the day, one outside
it, a log ahead of the newest, a name that is not a GKG file); the cap and its warning; the lag in all three modes;
https on every request; the order of table creation and the log read; exit code 2 on a refusal and on a bad
listing; a file with broken compressed data. No test uses the network or a database.

Run for real on December 4, 2026: `--resume --dry-run` (35 files, nothing written) and `--resume` (36 files, 319
stories kept, no "not published" answers, one dropped connection retried). Those runs were on `52f2cb39`; the
second commit was checked by its tests only.

Not tested: the nightly command itself.

## Verdict

**approve-with-nits.** Nothing blocks the merge. The four defects are fixed on the branch; the fix commit was read
by the coordinator, not re-read by the subagent.
