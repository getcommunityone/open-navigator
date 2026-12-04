---
pr: 1743
branch: fix/1632-numpy-2-pyarrow
title: "fix(deps): lock NumPy 2, which pyarrow 26 needs to import"
author: jcbowyer
reviewed_at: 2026-12-04
reviewer: github-actions
head_sha: c9f927f0538bd1ec6cd1901eb82d6007b2982f92
verdict: approve
---

# PR Review: fix(deps): lock NumPy 2, which pyarrow 26 needs to import

## Summary

Automated review (#648) for PR #1743 on `fix/1632-numpy-2-pyarrow`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/hosting/pyproject.toml`
- `packages/ingestion/pyproject.toml`
- `packages/ingestion/tests/test_lock_numpy_pyarrow.py`
- `packages/llm/src/llm/gemini/README.md`
- `packages/llm/src/llm/gemini/diarize_postprocess.py`
- `packages/llm/tests/test_diarize_install_hint.py`
- `packages/scrapers/pyproject.toml`
- `requirements-transcript-diarize.txt`
- `requirements.txt`
- `uv.lock`
- `web_docs/docs/development/python-packaging.md`

## CI Status

See the PR checks on `c9f927f0538b`.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets / credentials: clean (heuristic)
- Fabricated data / personal / destructive: see findings

## Strengths

- Automated scans found no secret/credential patterns in added lines.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None from automated heuristics.

### 🔵 Nit (Minor)

None from automated heuristics.

## Verdict

**approve**
