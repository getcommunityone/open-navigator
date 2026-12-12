---
pr: 3284
branch: fix/3273-retry-audio-upload
title: "fix(llm): retry dropped Gemini audio uploads before transcription (#3273)"
author: jcbowyer
reviewed_at: 2026-12-11
reviewer: GitHub Actions, independent read-only reviewer and coordinator
head_sha: 681080d483188491ceca218d11518ac3eda401a0
verdict: approve
---

# PR Review: fix(llm): retry dropped Gemini audio uploads before transcription (#3273)

## Summary

The upload of an OpenPublica audio slice can now recover from a dropped connection.
Only the free Files API upload is retried. HTTP refusals still propagate, and neither
activation polling nor the paid transcription is in the loop. The regression tests
reproduced the failure before the fix and now pass. Approve.

## Scope of Change

- Three files (+71 / -4): `openpublica_audio.py`, `test_openpublica_audio.py` and
  `web_docs/docs/development/topic-sentiment-diarization-plan.md`.
- Areas: `packages/llm`, `web_docs`.
- `681080d48` fix(llm): retry dropped Gemini audio uploads before transcription (#3273)
- Range reviewed: `0a3856117..681080d48`. The following commit `0b004a5b4` added only this review.

## CI Status

| Check | Status on `0b004a5b4` |
|---|---|
| Frontend Build | Pass |
| Documentation Build | Pass |
| Backend Tests | Pass |
| API Types | Pass |
| PR conventions | Pass |
| Docker Build Test | Skipped (no relevant change) |

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: clean. Warnings log the exception class, wait and retry count only.
- Fabricated data: clean. The fake Files API is confined to tests.
- Personal data: clean. No user information in the change.
- Destructive changes: clean. No data, schema or cleanup operations changed.

## Strengths

- The same slice is submitted from its path on each attempt. No retries follow a successful upload.
- The final transport exception is preserved. The retry count and waits are bounded and tested.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None.

### 🔵 Nit (Minor)

None.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue and commits | Yes | Branch and PR link #3273; conventional commits with agent attribution. |
| Data and privacy | Yes | No served data, logging of private details, or model input changes. |
| Python and logging | Yes | Existing library under `packages/`; Loguru warnings. |
| Docs | Yes | Pass 1 plan documents retry scope. Unrelated link warnings tracked in #3283. |
| Regression and dependent tests | Yes | Offline LLM and ingestion suites passed. |
| dbt, naming, keys, years, UI scope and evidence | N/A | No data or UI change. |

## Test Coverage

Four new cases failed before the fix. The full audio module passed all 32 tests, including
recovery after disconnect and connect/read timeouts, two logged retries with one- and two-second
waits, failure after three attempts, no retry on a Gemini 429, and the unchanged YouTube path.
Across LLM and ingestion, 2,651 passed and one skipped. Ruff, IDE lint, the diff check and docs
build passed. No live upload, paid request or batch run was needed.

## Verdict

**approve**
