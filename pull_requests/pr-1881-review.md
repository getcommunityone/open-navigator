---
pr: 1881
branch: fix/1403-durable-usage-log
title: "fix(usage): fsync usage rows per call and resolve worktree logs to main checkout"
author: jcbowyer
reviewed_at: 2026-12-04
reviewer: subagent (research) and coordinator
verdict: approve
---

# PR Review: fix(usage): fsync usage rows per call and resolve worktree logs to main checkout

## Summary
Flushes and calls `os.fsync(fh.fileno())` on every usage JSONL write in `packages/llm/src/llm/usage/calls.py`, resolves linked git worktrees back to the main checkout's `data/logs/llm_usage` directory via `.git` / `commondir` metadata, and adds `LLM_USAGE_DIR` as an env var alias alongside `LLM_USAGE_LOG_DIR`. Updates CLI help text, docstrings, `web_docs/docs/development/llm-usage-tracking.md`, and regression tests in `packages/llm/tests/test_usage.py`. The subagent reviewer's should-fix finding (checking `gitdir.parent.parent.parent.is_dir()` on the fallback worktree path so container-mounted worktrees with nonexistent host paths fall back safely to `checkout_root`, plus unconditional `.resolve()` and a regression test for that case) has been addressed. Verdict: **approve**.

## Scope of Change
- Files changed: 6 (+149 / -15, excluding review file)
- Areas touched: packages/llm / web_docs
- Range reviewed: `c908ee77..HEAD`

## CI Status
| Check | Status |
|---|---|
| Frontend Build (TypeScript + Vite) | Pass (prior head; re-running on polish commit) |
| Documentation Build (Docusaurus) | Pass (prior head; re-running on polish commit) |
| Backend Tests (Python) | Pass (prior head; re-running on polish commit) |
| API Types (OpenAPI -> TypeScript) | Pass (prior head; re-running on polish commit) |
| PR conventions (linked issue) | Pass |
| Write pull_requests/pr-N-review.md | Pass |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** clean — no API keys, passwords, tokens, credentialed URLs, `.env` values, or cookies.
- **Fabricated data in a served path:** clean — `api/` and `web_app/src/` are untouched.
- **Personal data / privacy & data ethics:** clean — `CONTEXT_LABELS` allowlist in `calls.py` is unchanged; no private personal data or sensitive traits.
- **Destructive or bulky data changes:** clean — no `data/cache/` deletions, bulky files, or warehouse mutations.

## Strengths
- Per-call `flush()` + `os.fsync()` guarantees recorded usage rows survive container restarts and abrupt process termination.
- Pure-Python `.git` / `commondir` resolution eliminates worktree log splitting without spawning a `git` subprocess, while falling back safely when a container-mounted worktree points at a nonexistent host path.
- Preserves full backward compatibility with `LLM_USAGE_LOG_DIR` while honoring `LLM_USAGE_DIR` per #1403's contract.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
- `packages/llm/src/llm/usage/calls.py:178-179` (resolved): added `and gitdir.parent.parent.parent.is_dir()` to the fallback worktree branch and called `.resolve()` unconditionally, with a regression test covering a worktree whose `gitdir` target does not exist.

### 🔵 Nits / suggestions (Minor)
- Noted in review that `test_append_row_fsyncs_per_call` directly asserts per-call `os.fsync`, complemented by the `os._exit(1)` subprocess smoke test.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Pass | Branch `fix/1403-durable-usage-log`, PR closes #1403, issue has all four sections |
| Conventional Commits | Pass | Conventional commit subjects used |
| No fabricated data | Pass | Scan clean |
| New Python in `packages/` | Pass | All Python edits under `packages/llm/`; nothing in `scripts/` |
| dbt / Naming / Keys / Calendar years | N/A | No dbt, SQL, or wire-schema changes |
| Scope label / Match evidence | N/A | No `web_app/` or `api/` changes |
| Docs | Pass | Updated `web_docs/docs/development/llm-usage-tracking.md`; Docusaurus build passed |
| Telemetry and logging | Pass | Uses existing `loguru` logger in `calls.py` |
| Tests | Pass | Regression tests cover `fsync`, `os._exit(1)`, `LLM_USAGE_DIR`, linked worktree resolution, and nonexistent host `gitdir` fallback |
| Shared libraries | Pass | Full `packages/llm/tests` passed (612+ tests); workspace dependents (`packages/ingestion`, `api/routes/chat_meetings.py`) only import `llm.usage.prices` |

## Test Coverage
- Local `pytest packages/llm/tests/test_usage.py`: 45 passed.
- Local `pytest packages/llm/tests`: 612 passed.
- Local `ruff check` on all 5 changed Python files: all checks passed.
- Local `cd web_docs && npm run build`: succeeded.

## Verdict
**approve** — ready to squash-merge once required CI checks are green on the latest commit.
