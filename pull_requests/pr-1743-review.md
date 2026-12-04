---
pr: 1743
branch: fix/1632-numpy-2-pyarrow
title: "fix(deps): lock NumPy 2, which pyarrow 26 needs to import"
author: jcbowyer
reviewed_at: 2026-12-04
reviewer: coordinator (Claude Code)
head_sha: c9f927f0
verdict: approve-with-nits
---

# PR Review: fix(deps): lock NumPy 2, which pyarrow 26 needs to import

## Summary

`uv.lock` pinned NumPy 1.26.4 beside `pyarrow` 26, which refuses to import with NumPy 1. A venv built from the lock
could not read parquet, and 28 ingestion tests failed on the owner's machine while CI stayed green. The PR removes
the one cap that held the lock on NumPy 1 (the scrapers `ocr` extra), declares `numpy>=2` where `pyarrow` is
declared, re-locks NumPy only, and adds a test on the lock. It also corrects docs and an error message that told
the reader to install a `numpy<2` pin into the main venv. The author of the change wrote this review; no second
reader looked at it. Verdict: approve-with-nits.

## Scope of Change

- Files changed: 11, plus this review file
- Areas touched: packages (ingestion, hosting, scrapers, llm), root requirements, `uv.lock`, web_docs
- Commits:
  - `c9f927f0` fix(deps): lock NumPy 2, which pyarrow 26 needs to import
  - `9430aaae` docs(pr-1743): auto-write rubric review [skip review] (replaced by this file)
- Range reviewed: `9ce0f3fa..c9f927f0`

## CI Status

Read on `9430aaae`, which differs from `c9f927f0` only by the bot's review file. The checks run again on the commit
that adds this file, and the merge waits for them.

| Check | Status |
|---|---|
| Documentation Build (Docusaurus) | pass |
| Frontend Build (TypeScript + Vite) | pass |
| Backend Tests (Python) | pass |
| API Types (OpenAPI -> TypeScript) | pass |
| PR conventions (linked issue) | pass |
| Docker Build Test (Full Stack) | pass (not required) |

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: clean. The repo's secret and private-key hooks passed on the commit.
- Fabricated data in a served path: clean. No served path changes.
- Personal data: clean.
- Privacy and data ethics: clean. Nothing here fetches, stores or shows data about people.
- Destructive or bulky data changes: clean. `uv.lock` grows by 163 lines (wheel entries for two NumPy versions).

## Strengths

- The cause was traced before anything was changed: nothing installed needed NumPy 1, the lock's pin came from a
  single optional extra, and CI could not see it because it never reads the lock.
- The requirement `pyarrow` leaves undeclared is now declared, so a resolver enforces it.
- The lock test fails on the old lock and names the reason in its message.
- The lock diff changes no version except NumPy's.
- The OCR cap was not dropped on trust: the real `ocr_pdf_text` read a scanned test page in a venv built from the
  new lock.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

None in the diff.

### 🔵 Nits / suggestions (Minor)

1. **`requirements-transcript-diarize.txt:7`: the `numpy<2` pin stays, and it looks out of date.**
   `packages/llm/src/llm/gpu/diarize_common.py:21` says WhisperX 3.8 needs `numpy>=2.1`. The PR only stops the docs
   from sending that pin into the main venv; whether the pin can go is #1742, with this evidence added there.
2. **The OCR check used the locked versions** (onnxruntime 1.27.0, pymupdf 1.27.2.3, opencv-python 4.11.0.86), not
   the newer ones in the owner's venv, where RapidOCR is not installed. `--ocr` was not run in the main venv.
3. **`packages/ingestion/tests/test_lock_numpy_pyarrow.py` guards the whole workspace from inside one package's
   tests.** It sits beside the package that declares `pyarrow`, which is reasonable; a root `tests/` file would be
   as good.
4. **`web_docs/docs/development/python-packaging.md`, step 2 of "After a dependency change"** shows the #1632
   packages as its example. The sentence above it says so; a reader fixing a different drift has to swap them.

Found while verifying, each logged as its own issue and none caused by this change:

- #1753: running the root tests locally ends the real `open-navigator` tmux session, so the API, web app and docs
  stop. This happened during this PR's verification; the stack was restarted with `./start-all.sh`.
- #1746: the Georgia contact-scraper golden test fails on four counties and spins for minutes on a fifth, on a
  machine with the crawl cache.
- #1751: in the local warehouse, one sensitive trending term's evidence carries a speaker name, because the served
  flag is older than the upstream one.
- #1752: three yearly totals disagree with their source tables in the local warehouse.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Branch `fix/1632-numpy-2-pyarrow`; `Closes #1632`; four parts present |
| Conventional Commits | Yes | Agent commit carries the co-author trailer |
| No fabricated data | n/a | |
| New Python in `packages/` | Yes | Two test files, one message change |
| dbt for transformations | n/a | |
| Naming | n/a | |
| Keys | n/a | |
| Calendar years | n/a | |
| Scope label matches filter | n/a | |
| Match evidence on filtered tiles | n/a | |
| Docs | Yes | `python-packaging.md` gains "NumPy 2" and "After a dependency change"; the issue asked for that note |
| Telemetry and logging | n/a | |
| Tests | Yes | Both new tests were seen to fail first, for the stated reason |
| Shared libraries | Yes | ingestion, llm, scrapers and hosting tests pass on NumPy 2 locally and in CI |

## Test Coverage

Tested: the lock pairs `pyarrow` 26 with NumPy 2 for every Python version it locks; the WhisperX hint names a venv
of its own. Verified by hand: OCR on NumPy 2.5.5 from the new lock; `requirements.txt` resolves on Python 3.11 with
NumPy 2.4.6, the same as before the change; the owner's venv on NumPy 2.5.5 runs the ingestion suite with 0 failures
(28 before). The whole suite locally, without `db` and `live` tests and without the Georgia golden file: 3,939
passed. Its 10 failures were 6 from telemetry packages missing in that venv (installed, now passing) and 4
comparisons with the local warehouse (#1751, #1752). None mentions NumPy or pyarrow.

Not tested: a full install of `requirements.txt` into a new venv followed by `pip check` (several GB). The Intel
and CPU requirement files were not resolved; neither pins NumPy below 2.

The production image is not at risk: `Dockerfile.huggingface` installs `requirements.txt` (NumPy 2.4.6 either way)
and then the packages with `--no-deps`, so the new floor in the two `pyproject.toml` files is not read there.

## Verdict

**approve-with-nits.** Nothing blocks the merge. The nits are recorded here and in #1742; none needs a change on
this branch.
