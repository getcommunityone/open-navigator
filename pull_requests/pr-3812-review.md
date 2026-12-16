---
pr: 3812
branch: docs/1742-whisperx-venv-recipe
title: "docs(llm): a working .venv-diarize recipe for local WhisperX, without the NumPy 1 pin"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: coordinator (cloud worker 2)
verdict: approve-with-nits
---

# PR Review: docs(llm): a working .venv-diarize recipe for local WhisperX, without the NumPy 1 pin

## Summary
This replaces the unresolvable local WhisperX requirements (`numpy<2` plus `torch>=2.13` against WhisperX 3.8's own
torch 2.8 pin) with the GPU path's WhisperX range on NumPy 2. It also documents a separate `.venv-diarize` that
installs `core-lib` and `llm` with `--no-deps`, because WhisperX 3.8's `huggingface-hub<1` can't sit beside `llm`'s
`sentence-transformers>=6.3`. The recipe was installed and imported in a fresh venv. A full CPU diarize run still
needs `HF_TOKEN`, so the PR says `Refs`. No runtime code path changes, only an error message. Approve with nits.

## Scope of Change
- Files changed: 6 (+~110 / -~15)
- Areas touched: packages (llm), web_docs, repo root (requirements file, .gitignore)
- Commits: dca3ebb docs(llm): a working .venv-diarize recipe for local WhisperX, without the NumPy 1 pin
- Range reviewed: `origin/main..dca3ebb`

## CI Status
| Check | Status |
|---|---|
| Backend Tests, Frontend Build, Documentation Build, API Types | queued at review time |
| PR conventions | queued |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean. `HF_TOKEN=...` is a placeholder in the docs.
- Fabricated data in a served path: clean (none touched).
- Personal data / privacy: clean.
- Destructive data changes: clean.

## Strengths
- Each claim in the doc is labelled checked or not checked, with the versions that resolved.
- A guard test ties the local file to `llm.gpu.diarize_common.WHISPERX_PACKAGES`, so the two install paths can't drift
  apart again.
- No `numpy<2` cap is added to any workspace package, which follows the "NumPy 2" rule in `python-packaging.md`.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- `requirements-transcript-diarize.txt` repeats the `llm`/`core-lib` dependency floors by hand. If either package
  adds a runtime dependency on the diarize path, the file has to follow. A test could compare it with the two
  `pyproject.toml` files, minus `sentence-transformers` and `datasketch`.
- The CPU-only extra index for torch is described in the doc but wasn't exercised (`download.pytorch.org` is blocked
  in the cloud session).

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | `docs/1742-…`; `Refs #1742`; the issue has all four parts |
| Conventional Commits | ✅ | co-author trailer present |
| No fabricated data | ✅ | |
| New Python in `packages/` | ✅ | test in `packages/llm/tests` |
| Docs | ✅ | `web_docs/docs/development/python-packaging.md`, kebab-case, existing page |
| Tests | ✅ | guard test fails on the old file (numpy<2, torch floor) |
| Shared libraries | ✅ | only an error string changed in `llm`; llm test run locally |
| GPU and paid compute | ✅ | no GPU or paid run; CPU and resolver checks only |

## Test Coverage
`packages/llm/tests/test_diarize_requirements_1742.py`: 4 passed locally. Manual check: a fresh Python 3.11 venv installed
from the file, then `--no-deps` llm/core-lib, and the imports listed in the PR body succeeded. Not covered: an end-to-end
diarization (needs `HF_TOKEN` and model downloads).

## Verdict
approve-with-nits. Merge once the required checks are green.
