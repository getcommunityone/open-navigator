---
pr: 3708
branch: feat/451-mlflow-transcript-tracing
title: "feat(llm): trace each transcript analysis run with MLflow"
author: claude (cloud worker 8)
reviewed_at: 2026-12-15
reviewer: python-packages-specialist subagent (read-only) and coordinator
verdict: approve-with-nits
---

# PR Review: feat(llm): trace each transcript analysis run with MLflow

## Summary
Adds `llm.tracing` and writes one MLflow trace per analyzed meeting (transcript load, model call, parse and save) and
one per collected batch result. The trace id goes into the analysis meta file as `mlflow_trace_id`. Traces hold IDs,
sizes, model, prompt hash and token counts; text only on opt-in; credential-looking keys are dropped. Tracing is a
no-op with `LLM_TRACING=0` or without MLflow, and a tracing error never stops an analysis. The reviewer found no
correctness bug. Its one Important point (no Jev screening record) was fixed in `e7fe1a6`. Verdict: approve-with-nits.

## Scope of Change
- Files changed: 8 (+527 / -35)
- Areas touched: packages (llm), web_docs, .gitignore
- Commits:
  - a224c90 feat(llm): trace each transcript analysis run with MLflow
  - e7fe1a6 fix(llm): record the Jev decision and every outcome on the meeting trace
- Range reviewed: `474608704..e7fe1a6a3`

## CI Status
| Check | Status |
|---|---|
| Frontend Build | see PR checks on e7fe1a6a3 |
| Documentation Build | see PR checks on e7fe1a6a3 |
| Backend Tests | see PR checks on e7fe1a6a3 |
| API Types | see PR checks on e7fe1a6a3 |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean. Tests use the literal "secret-key" stub and assert it never reaches a span.
- Fabricated data in a served path: clean (no `api/` or `web_app/` change).
- Personal data: clean. Traces carry video and jurisdiction IDs and counts; transcript text only with `LLM_TRACE_TEXT=1`.
- Destructive data changes: clean.

## Strengths
- Context-manager handling re-raises the original exception after closing the span; start/close failures are logged at debug.
- Existing callers unchanged: `extra_meta` is passed to `save_part1_response` only when a trace id exists.
- Tests read real persisted traces back from a temporary SQLite store, with artifacts kept in `tmp_path`.
- The llm test conftest turns tracing off by default, so other tests write no `mlruns/`.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
- ~~No Jev screening record~~ (`meeting_transcript_policy.py`, root span). Fixed in e7fe1a6: `jev_decision` is
  `kept` or `not_screened`; the docs say skipped videos have no trace, since the screen runs before selection.
### 🔵 Nits / suggestions (Minor)
- ~~Early exits recorded no outcome~~: fixed (`transcript_only`).
- `set_text` records opted-in text whole, past the 200-character cap: intended; docstring now says so.
- `mlflow` is not a declared dependency of `communityone-llm` (it comes through `communityone-agents`); a batch host
  without it simply writes no traces. Documented.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Branch `feat/451-...`, `Closes #451`; the issue has the four parts |
| Conventional Commits | Yes | Both commits, with co-author trailer |
| No fabricated data | Yes | |
| New Python in `packages/` | Yes | `packages/llm/src/llm/tracing.py`; nothing in `scripts/` |
| dbt for transformations | N/A | |
| Naming / Keys / Calendar years | N/A | |
| Docs | Yes | `ai-overview.md`, `context-engineering.md` |
| Telemetry and logging | Yes | loguru |
| Tests | Yes | `test_tracing_451.py` (8) |
| Shared libraries | Yes | `packages/llm/tests` run; dependents of the changed functions are only llm tests |

## Test Coverage
- `packages/llm/tests/test_tracing_451.py`: 8 passed (secret filtering, off switch, meta key, persisted spans, text opt-in, `process_one_video` with stubbed model).
- `packages/llm/tests`: 903 passed, 1 failed (`test_jev_analyze_gate::test_iter_videos_skips_jev_gated_ids`, `ModuleNotFoundError: yt_dlp` in this container; fails on `main` too).
- Not run: a real Gemini analysis or batch collect (paid calls).

## Verdict
approve-with-nits: nothing blocking; merge once required CI is green.
